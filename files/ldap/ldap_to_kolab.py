#!/usr/bin/env python3
"""Turn an LDIF dump of the directory server of a 2.x machine into LDIF that
ldapmodify can load into the directory server that setup-kolab made.

Usage: ldap_to_kolab.py DUMP.ldif BASE_DN > KOLAB.ldif

The dump comes from ldapsearch (all user attributes, no operational ones).
What the script does:

- the entry of the base DN itself is left out (the new server has it);
- attributes that the server maintains (entryUUID, nsUniqueId, timestamps,
  creatorsName, memberOf and the like) are dropped;
- an entry with the object class inetOrgPerson gets the object classes
  kolabInetOrgPerson and mailRecipient, and the old address attributes
  mailAlternateAddress and mailLocalAddress become alias, which Kolab reads;
- every entry with a userPassword is written twice: as an entry to add and as
  a modification that replaces the password, so that a user that the role made
  again keeps the old password hash.

ldapmodify -a -c reads the result: an entry that exists is an error that -c
skips, and the modification still runs.
"""

import sys

SERVER_ATTRIBUTES = {
    "entryuuid",
    "nsuniqueid",
    "entryid",
    "parentid",
    "entrydn",
    "numsubordinates",
    "subschemasubentry",
    "hassubordinates",
    "createtimestamp",
    "modifytimestamp",
    "creatorsname",
    "modifiersname",
    "memberof",
    "nsds5replconflict",
    "passwordexpirationtime",
    "pwdchangedtime",
    "pwdfailuretime",
    "passwordgraceusertime",
    "nsaccountlock",
}

RENAMED_ATTRIBUTES = {
    "mailalternateaddress": "alias",
    "maillocaladdress": "alias",
}

KOLAB_PERSON_CLASSES = ("kolabInetOrgPerson", "mailRecipient")


def unfold(text):
    """The logical lines of LDIF: a line that starts with a space continues
    the one before it. Comments are dropped."""
    lines = []
    for raw in text.splitlines():
        if raw.startswith(" ") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return [line for line in lines if not line.startswith("#")]


def split_attribute(line):
    """(name, separator, value): the separator keeps ':' or '::' (base64)."""
    name, _, rest = line.partition(":")
    separator = ":"
    if rest.startswith(":"):
        separator = "::"
        rest = rest[1:]
    elif rest.startswith("<"):
        separator = ":<"
        rest = rest[1:]
    return name.strip(), separator, rest.lstrip(" ")


def parse(text):
    """The entries of an LDIF text: lists of (name, separator, value)."""
    entries = []
    current = []
    for line in unfold(text) + [""]:
        if line.strip() == "":
            if current:
                entries.append(current)
                current = []
            continue
        current.append(split_attribute(line))
    return [entry for entry in entries if entry[0][0].lower() == "dn"]


def transform(entry, base_dn):
    """The records (lists of lines) for one entry, or [] for none."""
    dn_name, dn_separator, dn_value = entry[0]
    if dn_separator == ":" and dn_value.strip().lower() == base_dn.lower():
        return []
    attributes = []
    for name, separator, value in entry[1:]:
        lower = name.lower()
        if lower in SERVER_ATTRIBUTES:
            continue
        name = RENAMED_ATTRIBUTES.get(lower, name)
        attributes.append((name, separator, value))
    classes = [
        value.lower() for name, _, value in attributes if name.lower() == "objectclass"
    ]
    if "inetorgperson" in classes:
        for missing in KOLAB_PERSON_CLASSES:
            if missing.lower() not in classes:
                attributes.append(("objectClass", ":", missing))
    seen = set()
    unique = []
    for name, separator, value in attributes:
        key = (name.lower(), separator, value)
        if key not in seen:
            seen.add(key)
            unique.append((name, separator, value))
    dn_line = f"{dn_name}{dn_separator} {dn_value}"
    records = [[dn_line] + [f"{n}{s} {v}" for n, s, v in unique]]
    passwords = [(n, s, v) for n, s, v in unique if n.lower() == "userpassword"]
    if passwords:
        records.append(
            [dn_line, "changetype: modify", "replace: userPassword"]
            + [f"{n}{s} {v}" for n, s, v in passwords]
        )
    return records


def convert(text, base_dn):
    """The whole result as LDIF text."""
    records = []
    for entry in parse(text):
        records.extend(transform(entry, base_dn))
    return "".join("\n".join(record) + "\n\n" for record in records)


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as handle:
        sys.stdout.write(convert(handle.read(), argv[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
