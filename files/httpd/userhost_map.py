#!/usr/bin/env python3
"""RewriteMap helper of the user web sites (<label>.<domain>).

Apache starts this program once (RewriteMap prg:) and writes one key per line:
<label>@<domain>, the first label and the domain of the host name, already
checked by a RewriteCond. The answer is the public_html directory of the user
that owns the site, or NULL.

The names come from the directory server, not from the Apache configuration
and not from the users list of the role, so a user that is added in any other
way (the Kolab web admin, a script) gets a site too. The helper reads uid,
givenName, sn, homeDirectory and uidNumber of all POSIX accounts with a
read-only account over LDAPS (the LDAP client that the role configured: the
CA file).

Nothing is computed on a schedule. The helper keeps one connection to the
directory server with the content synchronization search (RFC 4533,
refreshAndPersist; python-ldap): the server sends the entries once, and then
one message for every change. The label index is built again, in memory and
without asking LDAP, only when such a message arrives or when the
configuration file changes. A request never waits for LDAP: it reads the index
that exists. The helper answers its first request after the first refresh has
finished (at most STARTUP_WAIT seconds). When the connection breaks, the old
index stays and the helper connects again with growing pauses; the new
connection starts with a full refresh, no cookie is kept.

Without python-ldap, or when the directory server does not know the
synchronization control (the Content Synchronization and Retro Changelog
plugins are off), the helper falls back to ldapsearch: it reads all accounts
once, and again only when a request names a label that is not known (a new
user), at most every MIN_REFRESH seconds. A user that is removed or renamed
stays until such a request. The helper then tries the synchronization again.
A change of the LDAP settings of the configuration needs a restart of Apache.

Names of one user, as labels (hyphens, no dots):
- the uid (the login name; wins over every other claim on the same label)
- family mode: the first name; otherwise: first initial + surname
- firstname-surname
Each one as written (lowercase, accents kept; a browser sends it as punycode,
xn--...) and folded to ASCII. A label that two users claim belongs to nobody;
the program logs it. A reserved label (kolab, webdav, ...) is never a site.
A domain that belongs to one family ("surname" in the configuration) serves
only the users with that surname.

The configuration file (written by the role, no user data) looks like:
{"family_mode": true,
 "reserved": ["www", "kolab"],
 "domains": {"suhan.cz": {}, "balla.global": {"surname": "balla"}},
 "ldap": {"uri": "ldaps://suhan.cz", "base": "ou=people,dc=suhan,dc=cz",
          "bind_dn": "uid=userhost,ou=Services,dc=suhan,dc=cz",
          "password_file": "/etc/httpd/userhost-ldap.pw"}}
"""

import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
from typing import NamedTuple, Optional

try:
    from unidecode import unidecode
except ImportError:  # the folding below handles the Latin accents
    unidecode = None

try:
    import ldap
    from ldap.ldapobject import SimpleLDAPObject
    from ldap.syncrepl import SyncreplConsumer
except ImportError:  # the helper falls back to ldapsearch
    ldap = None

CONFIG_FILE = "/etc/httpd/userhost.json"
HOME_PREFIX = "/home/"
MIN_UID = 1000
MIN_REFRESH = 5
STARTUP_WAIT = 20
RETRY_MIN = 5
RETRY_MAX = 300
LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
DOMAIN = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?$")
ATTRIBUTES = ["uid", "givenName", "sn", "homeDirectory", "uidNumber"]
ACCOUNTS = "(&(objectClass=posixAccount)(uid=*))"


class Unsupported(Exception):
    """No content synchronization: no python-ldap, or the server refuses it."""


def log(message):
    """Write a message to stderr, where Apache collects it."""
    print(f"userhost_map: {message}", file=sys.stderr, flush=True)


def clean(text):
    """Lowercase, without spaces and apostrophes (as the usernames of the role)."""
    return re.sub(r"[ ']", "", str(text).strip().lower())


def ascii_fold(text):
    """The text with its accents removed, as ASCII where possible."""
    if unidecode is not None:
        return unidecode(text)
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def is_ascii(text):
    """Whether the text has only ASCII characters."""
    try:
        text.encode("ascii")
    except UnicodeEncodeError:
        return False
    return True


def forms(text):
    """The writings of a name: as written, and folded to ASCII if that differs."""
    plain = clean(text)
    found = [plain] if plain else []
    folded = clean(ascii_fold(plain))
    if folded and folded != plain and is_ascii(folded):
        found.append(folded)
    return found


def idna_label(text):
    """Punycode form of a label, or None if it is no valid host label."""
    try:
        return text.encode("idna").decode("ascii")
    except UnicodeError:
        return None


def user_labels(user, family_mode):
    """The labels that a user claims besides the uid."""
    firsts = forms(user.get("givenName", ""))
    lasts = forms(user.get("sn", ""))
    found = []
    for position, first in enumerate(firsts):
        last = lasts[min(position, len(lasts) - 1)] if lasts else ""
        if family_mode:
            found.append(first)
        elif last:
            found.append(first[:1] + last)
        if last:
            found.append(first + "-" + last)
    return found


def valid_label(text, reserved):
    """The punycode label of a text if it is a valid, not reserved label."""
    label = idna_label(text) if text else None
    if label and LABEL.match(label) and label not in reserved:
        return label
    return None


def build_index(users, config):
    """label -> user; also the labels that more than one user claims."""
    family_mode = bool(config.get("family_mode"))
    reserved = {name.lower() for name in config.get("reserved", [])}
    index = {}
    for user in users:
        label = valid_label(clean(user.get("uid", "")), reserved)
        if label:
            index.setdefault(label, user)
    claims = {}
    for user in users:
        for text in user_labels(user, family_mode):
            label = valid_label(text, reserved)
            if label and label not in index:
                claims.setdefault(label, {})[user.get("uid", "")] = user
    ambiguous = []
    for label, claimants in claims.items():
        if len(claimants) == 1:
            index[label] = next(iter(claimants.values()))
        else:
            ambiguous.append(label)
    return index, sorted(ambiguous)


def domain_allows(user, domain, config):
    """Is the user served on the domain? A family domain: same surname only."""
    rule = config.get("domains", {}).get(domain)
    if rule is None:
        return False
    surname = clean(rule.get("surname", ""))
    return not surname or surname in forms(user.get("sn", ""))


def resolve(label, domain, index, config):
    """The public_html directory for a label on a domain, or None."""
    user = index.get(label)
    if user is None or not domain_allows(user, domain, config):
        return None
    home = user.get("homeDirectory", "")
    try:
        uid_number = int(user.get("uidNumber", "0"))
    except ValueError:
        return None
    if uid_number < MIN_UID or not home.startswith(HOME_PREFIX):
        return None
    if ".." in home.split("/"):
        return None
    path = os.path.join(home, "public_html")
    return path if os.path.isdir(path) else None


class View(NamedTuple):
    """What a request reads: the configuration and the index made with it.

    The three belong together, so they are replaced in one step; a request
    never sees an index that does not match the configuration.
    """

    config: Optional[dict]
    labels: dict
    ambiguous: list


class Store:
    """The users of the directory server and the label index made from them."""

    def __init__(self):
        self.lock = threading.Lock()
        self.users = {}
        self.pending = None  # the users of a refresh that is not finished
        self.view = View(None, {}, [])
        self.ready = threading.Event()  # the first refresh has finished
        self.polling = False  # no synchronization: ldapsearch on demand
        self.built = 0.0

    @property
    def index(self):
        """label -> user, as built from the users and the configuration."""
        return self.view.labels

    @property
    def ambiguous(self):
        """The labels that more than one user claims."""
        return self.view.ambiguous

    def rebuild(self):
        """Make the index from the users in memory; the caller holds the lock."""
        config = self.view.config
        if config is None:
            return
        index, ambiguous = build_index(list(self.users.values()), config)
        changed = ambiguous != self.view.ambiguous
        self.view = View(config, index, ambiguous)
        if changed and ambiguous:
            log(
                "labels of more than one user, served for nobody: "
                + ", ".join(ambiguous)
            )

    def set_config(self, config):
        """Take a new configuration and build the index again."""
        with self.lock:
            self.view = self.view._replace(config=config)
            self.rebuild()

    def start_refresh(self):
        """A full refresh begins: its entries are kept apart until it is done."""
        with self.lock:
            self.pending = {}

    def entry(self, key, user):
        """An entry was added or changed (or is part of a refresh)."""
        if not user.get("uid"):
            return
        with self.lock:
            if self.pending is not None:
                self.pending[key] = user
            else:
                self.users[key] = user
                self.rebuild()

    def delete(self, keys):
        """Entries were deleted: remove them and build the index again."""
        with self.lock:
            target = self.users if self.pending is None else self.pending
            changed = [key for key in keys if target.pop(key, None) is not None]
            if changed and self.pending is None:
                self.rebuild()

    def refresh_done(self):
        """The refresh is complete: its users replace the old ones."""
        with self.lock:
            if self.pending is not None:
                self.users = self.pending
                self.pending = None
            self.rebuild()
            self.built = time.time()
        self.ready.set()

    def replace(self, users):
        """All users at once (ldapsearch)."""
        with self.lock:
            self.users = {user["uid"]: user for user in users if user.get("uid")}
            self.rebuild()
            self.built = time.time()
        self.ready.set()


STORE = Store()
CONFIG = {"mtime": None, "data": None}
CONFIG_LOCK = threading.Lock()
# Set by a request that names a label that is not known; only the ldapsearch
# fallback listens
WAKE = threading.Event()


def user_from_attrs(attrs):
    """A user dict from the attributes of an entry (names of any case, bytes)."""
    wanted = {name.lower(): name for name in ATTRIBUTES}
    user = {}
    for key, values in attrs.items():
        name = wanted.get(key.lower())
        if not name or not values or name in user:
            continue
        value = values[0]
        if isinstance(value, bytes):
            try:
                value = value.decode("utf-8")
            except UnicodeDecodeError:
                continue
        user[name] = value
    return user


def parse_ldif(text):
    """The entries of ldapsearch -LLL output as dicts (first value of each)."""
    entries, current = [], {}
    wanted = {name.lower(): name for name in ATTRIBUTES}
    for line in re.sub(r"\n ", "", text).splitlines():
        if not line.strip():
            if current:
                entries.append(current)
            current = {}
            continue
        key, separator, value = line.partition(":")
        key = key.lower()
        if not separator or key not in wanted:
            continue
        if value.startswith(":"):
            try:
                value = base64.b64decode(value[1:].strip()).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                continue
        elif value.startswith(" "):
            value = value[1:]
        current.setdefault(wanted[key], value)
    if current:
        entries.append(current)
    return entries


def fetch_users(config):
    """All accounts of the directory server, read with ldapsearch."""
    ldap_config = config["ldap"]
    command = [
        "ldapsearch",
        "-LLL",
        "-x",
        "-H",
        ldap_config["uri"],
        "-D",
        ldap_config["bind_dn"],
        "-y",
        ldap_config["password_file"],
        "-b",
        ldap_config["base"],
        "-s",
        "sub",
        ACCOUNTS,
    ] + ATTRIBUTES
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        timeout=15,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ldapsearch failed")
    return parse_ldif(result.stdout)


def follower_class():
    """The class of the synchronization connection; python-ldap must be there.

    It is built when it is needed, so that the module loads without python-ldap
    and follow() can fall back to ldapsearch.
    """

    class Follower(SimpleLDAPObject, SyncreplConsumer):
        """The connection of the synchronization search: it feeds the store."""

        def __init__(self, uri, store):
            SimpleLDAPObject.__init__(self, uri)
            self.store = store
            self.cookie = None

        def syncrepl_get_cookie(self):
            """The cookie of the search, as python-ldap asks for it."""
            return self.cookie

        def syncrepl_set_cookie(self, cookie):
            """Keep the cookie that python-ldap hands over."""
            self.cookie = cookie

        def syncrepl_entry(self, _dn, attrs, uuid):
            """An entry was added or changed; python-ldap passes the dn first."""
            self.store.entry(uuid, user_from_attrs(attrs))

        def syncrepl_delete(self, uuids):
            """Entries were deleted on the server."""
            self.store.delete(uuids)

        def syncrepl_present(self, uuids, **_options):
            """Not needed: every connection starts with a full refresh.

            python-ldap passes refreshDeletes as a keyword argument.
            """

        def syncrepl_refreshdone(self):
            """The server has sent the whole refresh."""
            self.store.refresh_done()

    return Follower


def follow(config):
    """Keep the store current with a refreshAndPersist search; ends by an error."""
    if ldap is None:
        raise Unsupported("python-ldap is not installed")
    settings = config["ldap"]
    refused = (
        ldap.UNAVAILABLE_CRITICAL_EXTENSION,
        ldap.PROTOCOL_ERROR,
        ldap.UNWILLING_TO_PERFORM,
    )
    try:
        connection = follower_class()(settings["uri"], STORE)
        connection.set_option(ldap.OPT_NETWORK_TIMEOUT, 10)
        with open(settings["password_file"], encoding="utf-8") as handle:
            password = handle.read()
        connection.simple_bind_s(settings["bind_dn"], password)
        STORE.start_refresh()
        msgid = connection.syncrepl_search(
            settings["base"],
            ldap.SCOPE_SUBTREE,
            mode="refreshAndPersist",
            filterstr=ACCOUNTS,
            attrlist=ATTRIBUTES,
        )
        STORE.polling = False
        while connection.syncrepl_poll(msgid=msgid, all=1):
            pass
    except refused as error:
        raise Unsupported(str(error)) from error
    raise RuntimeError("the directory server ended the synchronization")


def poll_once(config):
    """Without synchronization: read the accounts, then wait for a new label."""
    WAKE.clear()
    remaining = MIN_REFRESH - (time.time() - STORE.built)
    if remaining > 0:
        time.sleep(remaining)
    try:
        STORE.replace(fetch_users(config))
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        log(f"LDAP: {error}")
    WAKE.wait()


def step(config):
    """One round of the supervisor; True when it failed and the pause grows."""
    try:
        follow(config)
    except Unsupported as error:
        if not STORE.polling:
            log(
                f"no content synchronization ({error}); the accounts are read "
                "again when a label is not known"
            )
        STORE.polling = True
        poll_once(config)
        return False
    except Exception as error:  # pylint: disable=broad-except
        log(f"LDAP: {error}")
        return True
    return True


def supervisor():
    """The thread that keeps the store; the requests never wait for LDAP."""
    delay = RETRY_MIN
    while True:
        config = load_config()
        if config is None:
            time.sleep(RETRY_MIN)
            continue
        started = time.time()
        if step(config):
            # a connection that lived for a while was a good one
            delay = (
                RETRY_MIN if time.time() - started > 60 else min(delay * 2, RETRY_MAX)
            )
            time.sleep(delay)


def load_config():
    """The configuration, read again when the file has changed; None if unusable."""
    with CONFIG_LOCK:
        try:
            mtime = os.stat(CONFIG_FILE).st_mtime
        except OSError:
            return None
        if mtime != CONFIG["mtime"]:
            try:
                with open(CONFIG_FILE, encoding="utf-8") as handle:
                    data = json.load(handle)
            except (OSError, ValueError) as error:
                log(f"configuration: {error}")
                return None
            CONFIG.update(mtime=mtime, data=data)
            STORE.set_config(data)
        return CONFIG["data"]


def answer(key):
    """The public_html directory for a key <label>@<domain>, or None."""
    label, _, domain = key.strip().lower().partition("@")
    if not LABEL.match(label) or not DOMAIN.match(domain):
        return None
    config = load_config()
    if config is None:
        return None
    index = STORE.index
    if STORE.polling and label not in index:
        WAKE.set()
    return resolve(label, domain, index, config)


def main():
    """Start the supervisor, then answer one request per line of stdin."""
    threading.Thread(target=supervisor, daemon=True).start()
    # No miss because of a cold start; a directory server that does not answer
    # holds the first request for STARTUP_WAIT seconds, no longer
    STORE.ready.wait(STARTUP_WAIT)
    # Apache does not restart this program if it ends, so no error may end it
    for line in sys.stdin:
        try:
            result = answer(line)
        except Exception as error:  # pylint: disable=broad-except
            log(str(error))
            result = None
        print(result or "NULL", flush=True)


if __name__ == "__main__":
    main()
