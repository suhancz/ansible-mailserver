#!/usr/bin/env python3
"""RewriteMap helper of the user web sites (<label>.<domain>).

Apache starts this program once (RewriteMap prg:) and writes one key per line:
<label>@<domain>, the first label and the domain of the host name, already
checked by a RewriteCond. The answer is the public_html directory of the user
that owns the site, or NULL.

The names come from the directory server, not from the Apache configuration
and not from the users list of the role, so a user that is added in any other
way (the Kolab web admin, a script) gets a site too. The program reads
uid, givenName, sn, homeDirectory and uidNumber of all POSIX accounts with
ldapsearch (the LDAP client that the role configured: LDAPS, the CA file) and
a read-only account. A background thread rebuilds the index every
refresh_seconds, and at most every MIN_REFRESH seconds when a request names a
label that is not known (a new user). A request never waits for LDAP: it reads
the index that exists, so a slow or absent directory server stops no site. The
site of a new user answers NULL until the next rebuild (a few seconds), and
nothing is served before the first rebuild has finished.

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
{"family_mode": true, "refresh_seconds": 60,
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

try:
    from unidecode import unidecode
except ImportError:  # the folding below handles the Latin accents
    unidecode = None

CONFIG_FILE = "/etc/httpd/userhost.json"
HOME_PREFIX = "/home/"
MIN_UID = 1000
MIN_REFRESH = 5
LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
DOMAIN = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?$")
ATTRIBUTES = ["uid", "givenName", "sn", "homeDirectory", "uidNumber"]

STATE = {"mtime": None, "config": None, "index": {}, "built": 0.0}
# WAKE: a request named a label that is not in the index. LOCK: the
# configuration is read by the requests and by the thread that rebuilds.
WAKE = threading.Event()
LOCK = threading.Lock()


def log(message):
    print(f"userhost_map: {message}", file=sys.stderr, flush=True)


def clean(text):
    """Lowercase, without spaces and apostrophes (as the usernames of the role)."""
    return re.sub(r"[ ']", "", str(text).strip().lower())


def ascii_fold(text):
    if unidecode is not None:
        return unidecode(text)
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def is_ascii(text):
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
    ldap = config["ldap"]
    command = [
        "ldapsearch", "-LLL", "-x", "-H", ldap["uri"], "-D", ldap["bind_dn"],
        "-y", ldap["password_file"], "-b", ldap["base"], "-s", "sub",
        "(&(objectClass=posixAccount)(uid=*))",
    ] + ATTRIBUTES
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        universal_newlines=True, timeout=15, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ldapsearch failed")
    return parse_ldif(result.stdout)


def load_config():
    with LOCK:
        try:
            mtime = os.stat(CONFIG_FILE).st_mtime
        except OSError:
            return None
        if mtime != STATE["mtime"]:
            try:
                with open(CONFIG_FILE, encoding="utf-8") as handle:
                    STATE.update(config=json.load(handle), mtime=mtime, built=0.0)
            except (OSError, ValueError) as error:
                log(f"configuration: {error}")
                return None
        return STATE["config"]


def refresh(config, force):
    """Rebuild the index when it is old, or (force) not younger than MIN_REFRESH.

    True: rebuilt. False: LDAP failed, the old index stays. None: too young.
    """
    age = time.time() - STATE["built"]
    limit = MIN_REFRESH if force else int(config.get("refresh_seconds", 60))
    if age < limit:
        return None
    # A failure keeps the old index and is tried again after the same time
    STATE["built"] = time.time()
    try:
        index, ambiguous = build_index(fetch_users(config), config)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        log(f"LDAP: {error}")
        return False
    STATE["index"] = index
    if ambiguous:
        log("labels of more than one user, served for nobody: " + ", ".join(ambiguous))
    return True


def refresher():
    """The thread that keeps the index: the requests never wait for LDAP."""
    pending = False
    while True:
        try:
            config = load_config()
            if config is not None and refresh(config, force=pending) is not None:
                pending = False
        except Exception as error:  # pylint: disable=broad-except
            log(str(error))
        # A request that names an unknown label asks for an early rebuild; it
        # stays pending until a rebuild was tried (MIN_REFRESH holds it back)
        if WAKE.wait(timeout=1.0):
            pending = True
            WAKE.clear()


def answer(key):
    label, _, domain = key.strip().lower().partition("@")
    if not LABEL.match(label) or not DOMAIN.match(domain):
        return None
    config = load_config()
    if config is None:
        return None
    index = STATE["index"]
    if label not in index:
        WAKE.set()
    return resolve(label, domain, index, config)


def main():
    threading.Thread(target=refresher, daemon=True).start()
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
