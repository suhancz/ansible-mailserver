"""Filters for the user names of tasks/misc/normalize_users.yml."""

import re


def mailserver_raw_usernames(users, family_mode=False):
    """Return the name that each user's username is derived from.

    The explicit name if there is one; in family mode the first name;
    otherwise the first initial and the surname.
    """
    names = []
    for user in users:
        if "name" in user:
            names.append(user["name"])
        elif family_mode:
            names.append(user["firstname"])
        else:
            names.append(user["firstname"][:1] + user["surname"])
    return names


def mailserver_effective_users(users, converted):
    """Return the users with their effective names.

    converted holds the plain ASCII version of mailserver_raw_usernames, one
    for each user. The username is that text in lowercase without spaces and
    apostrophes; the name as the user gave it stays in name_input.
    """
    if len(users) != len(converted):
        raise ValueError(f"{len(converted)} converted names for {len(users)} users")
    return [
        {
            **user,
            "name": re.sub("[ ']", "", text.lower()),
            "name_input": user.get("name", ""),
        }
        for user, text in zip(users, converted)
    ]


USERNAME = re.compile("^[a-z]([a-z0-9-]{0,29}[a-z0-9])?$")
NO_LOGIN_SHELL = re.compile("(nologin|false)$")


def mailserver_os_login_users(passwd, shadow_lines, shells, uid_range, skip=None):
    """Return the names of the local accounts that may log in.

    passwd is the getent_passwd fact of the local files (name -> password,
    uid, gid, comment, home, shell), shadow_lines the lines of `getent -s files
    shadow`, shells the lines of /etc/shells that name a shell. An account
    counts when its user number is in uid_range, the list of UID_MIN and
    UID_MAX of /etc/login.defs, its shell is in /etc/shells and is not nologin or
    false, and it has a password: a hash that is not empty and does not start
    with ! or * (a locked account or none). Names in skip (the users of the
    role and the accounts that the directory has) and names that are not a
    valid username of the role are left out. The result is sorted.
    """
    skipped = set(skip or [])
    with_password = set()
    for line in shadow_lines:
        fields = line.split(":")
        if len(fields) > 1 and fields[1] and fields[1][0] not in "!*":
            with_password.add(fields[0])
    allowed_shells = {shell for shell in shells if not NO_LOGIN_SHELL.search(shell)}
    names = []
    for name, fields in passwd.items():
        if name in skipped or name not in with_password:
            continue
        if len(fields) < 6 or not USERNAME.match(name):
            continue
        if not str(fields[1]).isdigit() or fields[5] not in allowed_shells:
            continue
        if int(uid_range[0]) <= int(fields[1]) <= int(uid_range[1]):
            names.append(name)
    return sorted(names)


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_raw_usernames": mailserver_raw_usernames,
            "mailserver_effective_users": mailserver_effective_users,
            "mailserver_os_login_users": mailserver_os_login_users,
        }
