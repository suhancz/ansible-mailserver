"""Tests of files/ldap/ldap_to_kolab.py, which turns the LDIF dump of the
directory server of a 2.x machine into LDIF for the server of setup-kolab."""

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "dc=mailserver-ci,dc=org"
SPEC = importlib.util.spec_from_file_location(
    "ldap_to_kolab", ROOT / "files/ldap/ldap_to_kolab.py"
)
assert SPEC is not None and SPEC.loader is not None
ldap_to_kolab = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ldap_to_kolab)

DUMP = f"""\
dn: {BASE}
objectClass: top
objectClass: domain
dc: mailserver-ci

dn: ou=People,{BASE}
objectClass: organizationalUnit
ou: People
entryUUID: 1111

dn: uid=alice,ou=People,{BASE}
objectClass: inetOrgPerson
objectClass: posixAccount
uid: alice
cn: Alice Example
sn: Example
mail: alice@mailserver-ci.org
mailAlternateAddress: shop@mailserver-ci.org
mailLocalAddress: billing@mailserver-ci.net
userPassword: {{PBKDF2_SHA256}}abc
  def
modifyTimestamp: 20261225000000Z
nsUniqueId: 2222
memberOf: cn=wheel,{BASE}
description:: w4FnbmVz
"""


class ParseTest(unittest.TestCase):
    """The reading of LDIF."""

    def test_a_folded_line_is_joined(self):
        """A line that starts with a space continues the line before it."""
        entries = ldap_to_kolab.parse(DUMP)
        alice = entries[2]
        password = [v for n, _, v in alice if n == "userPassword"]
        self.assertEqual(password, ["{PBKDF2_SHA256}abc def"])

    def test_base64_values_keep_their_form(self):
        """A value with :: stays base64 in the output."""
        text = ldap_to_kolab.convert(DUMP, BASE)
        self.assertIn("description:: w4FnbmVz", text)


class TransformTest(unittest.TestCase):
    """The mapping of the entries."""

    def setUp(self):
        self.text = ldap_to_kolab.convert(DUMP, BASE)
        self.records = [r.splitlines() for r in self.text.strip().split("\n\n")]

    def test_the_base_entry_is_left_out(self):
        """The new server has the base entry."""
        self.assertNotIn(f"dn: {BASE}", [r[0] for r in self.records])

    def test_server_attributes_are_dropped(self):
        """Attributes that the server keeps are not loaded."""
        for name in ("entryUUID", "modifyTimestamp", "nsUniqueId", "memberOf"):
            self.assertNotIn(name + ":", self.text)

    def test_a_person_becomes_a_kolab_user(self):
        """inetOrgPerson gets the Kolab classes and alias for the old names."""
        alice = next(r for r in self.records if r[0].startswith("dn: uid=alice"))
        self.assertIn("objectClass: kolabInetOrgPerson", alice)
        self.assertIn("objectClass: mailRecipient", alice)
        self.assertIn("alias: shop@mailserver-ci.org", alice)
        self.assertIn("alias: billing@mailserver-ci.net", alice)
        self.assertFalse([line for line in alice if "mailAlternateAddress" in line])

    def test_other_entries_are_not_changed_into_users(self):
        """An organizational unit gets no Kolab class."""
        people = next(r for r in self.records if r[0] == f"dn: ou=People,{BASE}")
        self.assertNotIn("objectClass: kolabInetOrgPerson", people)

    def test_the_password_is_replaced_for_an_existing_user(self):
        """A second record replaces the hash of a user that exists."""
        changes = [r for r in self.records if "changetype: modify" in r]
        self.assertEqual(len(changes), 1)
        self.assertIn("replace: userPassword", changes[0])
        self.assertIn("userPassword: {PBKDF2_SHA256}abc def", changes[0])

    def test_a_second_run_gives_the_same_result(self):
        """The classes are not added twice when they are there already."""
        again = ldap_to_kolab.convert(self.text.replace("\n\n", "\n\n"), BASE)
        alice = [r for r in again.strip().split("\n\n") if "uid=alice" in r][0]
        self.assertEqual(alice.count("objectClass: kolabInetOrgPerson"), 1)


if __name__ == "__main__":
    unittest.main()
