#!/usr/bin/env python3
"""Convert passwd lines to LDIF entries of a directory server.

This replaces migrate_passwd.pl of MigrationTools, which came from the
archived CentOS 7 and EPEL 7 repositories. The output has the same attributes
as that script with the extended schema (the Kerberos part is not needed):
dn, uid, cn, the parts of the GECOS field, givenName, sn, mail, the mail
routing attributes, the object classes, the shadow attributes and the
password hash from the shadow file (only for root and uid 1000 and above),
loginShell, uidNumber, gidNumber, homeDirectory and gecos. Characters that
the directory does not take are replaced like the Perl script does.

The role installs this script and extract_user_data_to_migrate.sh in
/opt/mailserver/bin, links them into /usr/local/bin as passwd_to_ldif and
extract_user_data_to_migrate, and keeps them there, so that they can be used
by hand: the second script writes passwd.mig, group.mig, shadow.mig and
gshadow.mig of the users from uid 1000 on to /var/tmp, and this script turns
a passwd file into LDIF that ldapadd can load.

The role changes dn, sn, cn, uid, mail and the object classes afterwards, so
a difference in them does not matter. The script runs with the system Python 3
of AlmaLinux 8 (3.6), so it uses the standard library only. A tool that needs
a newer Python runs from the virtual environment in /opt/mailserver/venv.

Usage: passwd_to_ldif.py [--shadow FILE] [--base-dn DN] [--people-ou OU]
       [--mail-domain DOMAIN] [--mail-host HOST] PASSWD_FILE LDIF_FILE
"""

import argparse
import sys

TRANSLITERATION = {
    "\u00c4": "Ae",
    "\u00cb": "Ee",
    "\u00cf": "Ie",
    "\u00d6": "Oe",
    "\u00dc": "Ue",
    "\u00e4": "ae",
    "\u00eb": "ee",
    "\u00ef": "ie",
    "\u00f6": "oe",
    "\u00fc": "ue",
    "\u00ff": "ye",
    "\u00df": "ss",
    "\u00e9": "e",
    "\u00c6": "Ae",
    "\u00e6": "ae",
    "\u00d8": "Oe",
    "\u00f8": "oe",
    "\u00c5": "Ae",
    "\u00e5": "ae",
}
SHADOW_ATTRIBUTES = (
    ("shadowMin", 3),
    ("shadowMax", 4),
    ("shadowWarning", 5),
    ("shadowInactive", 6),
    ("shadowExpire", 7),
    ("shadowFlag", 8),
)
OBJECT_CLASSES = (
    "person",
    "organizationalPerson",
    "inetOrgPerson",
    "posixAccount",
    "top",
)


def ascii_text(text):
    """Replace the characters like migrate_passwd.pl does."""
    for char, replacement in TRANSLITERATION.items():
        text = text.replace(char, replacement)
    return text


def filled(value):
    """Tell whether a value is true in the sense of Perl (not '' or '0')."""
    return value not in ("", "0")


def read_shadow(path):
    """Return the shadow fields of every user of a shadow file."""
    users = {}
    try:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                fields = line.rstrip("\n").split(":")
                if fields[0]:
                    users[fields[0]] = fields
    except OSError:
        return {}
    return users


def shadow_lines(fields):
    """Return the LDIF lines of the shadow attributes of one user."""
    fields = list(fields) + [""] * (9 - len(fields))
    lines = ["objectClass: shadowAccount"]
    if fields[1]:
        lines.append("userPassword: {crypt}" + fields[1])
    if fields[2] != "":
        lines.append("shadowLastChange: " + fields[2])
    for name, index in SHADOW_ATTRIBUTES:
        if filled(fields[index]):
            lines.append(name + ": " + fields[index])
    return lines


def number(text):
    """Return an integer from a passwd field, 0 if it is not a number."""
    try:
        return int(text)
    except ValueError:
        return 0


def name_parts(user, gecos):
    """Return the common name, the given name and the surname."""
    common_name = gecos.split(",")[0] or user
    words = common_name.split()
    surname = words[-1] if words else ""
    return common_name, " ".join(words[:-1]), surname


def contact_lines(gecos):
    """Return the LDIF lines of the phone numbers and the room."""
    parts = (gecos.split(",") + ["", "", "", ""])[:4]
    office, work_phone, home_phone = parts[1:]
    lines = []
    if work_phone:
        lines.append("telephoneNumber: " + work_phone)
    if office:
        lines.append("roomNumber: " + office)
    if home_phone:
        lines.append("homePhone: " + home_phone)
    return lines


def mail_lines(user, options):
    """Return the LDIF lines of the mail address and the mail routing."""
    lines = []
    if options.mail_domain:
        lines.append("mail: {}@{}".format(user, options.mail_domain))
    if options.mail_host:
        lines += [
            "mailRoutingAddress: {}@{}".format(user, options.mail_host),
            "mailHost: " + options.mail_host,
            "objectClass: inetLocalMailRecipient",
        ]
    return lines


def password_lines(user, password, uid, shadow):
    """Return the LDIF lines of the password of root and the normal users."""
    if number(uid) != 0 and number(uid) < 1000:
        return []
    if user in shadow:
        return shadow_lines(shadow[user])
    return ["userPassword: {crypt}" + password]


def user_lines(fields, options, shadow):
    """Return the LDIF lines of one passwd line."""
    fields = list(fields) + [""] * (7 - len(fields))
    user, password, uid, gid, gecos, homedir, shell = fields[:7]
    common_name, given_name, surname = name_parts(user, gecos)
    lines = [
        "dn: uid={},{},{}".format(user, options.people_ou, options.base_dn),
        "uid: " + user,
        "cn: " + common_name,
    ]
    lines += contact_lines(gecos)
    if given_name:
        lines.append("givenName: " + given_name)
    lines.append("sn: " + surname)
    lines += mail_lines(user, options)
    lines += ["objectClass: " + name for name in OBJECT_CLASSES]
    lines += password_lines(user, password, uid, shadow)
    if shell:
        lines.append("loginShell: " + shell)
    lines += ["uidNumber: " + uid, "gidNumber: " + gid]
    lines.append("homeDirectory: " + homedir)
    if gecos:
        lines.append("gecos: " + gecos)
    return lines


def convert(passwd_text, options, shadow):
    """Return the LDIF text of a passwd file."""
    entries = []
    for line in passwd_text.splitlines():
        if not line.strip() or line.startswith(("#", "+")):
            continue
        fields = ascii_text(line).split(":")
        entries.append("\n".join(user_lines(fields, options, shadow)) + "\n")
    return "\n".join(entries)


def main(argv=None):
    """Run the conversion from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shadow", default="/etc/shadow")
    parser.add_argument("--base-dn", default="dc=example,dc=test")
    parser.add_argument("--people-ou", default="ou=People")
    parser.add_argument("--mail-domain", default="")
    parser.add_argument("--mail-host", default="")
    parser.add_argument("passwd_file")
    parser.add_argument("ldif_file")
    options = parser.parse_args(argv)
    with open(options.passwd_file, encoding="utf-8") as stream:
        text = stream.read()
    ldif = convert(text, options, read_shadow(options.shadow))
    with open(options.ldif_file, "w", encoding="utf-8") as stream:
        stream.write(ldif)
    return 0


if __name__ == "__main__":
    sys.exit(main())
