"""Tests of files/ldap/passwd_to_ldif.py."""

import importlib.util
import pathlib
import tempfile
import unittest

SCRIPT = (
    pathlib.Path(__file__).resolve().parent.parent
    / "files"
    / "ldap"
    / "passwd_to_ldif.py"
)
SPEC = importlib.util.spec_from_file_location("passwd_to_ldif", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

PASSWD = (
    "# comment\n"
    "\n"
    "alice:x:1001:1001:Alice Maria Example,R1,555-1,555-2:/home/alice:"
    "/bin/bash\n"
    "daemon:x:2:2:daemon:/sbin:/sbin/nologin\n"
    "m\u00fcller:x:1002:1002:Hans M\u00fcller:/home/mueller:/bin/bash\n"
)
SHADOW = "alice:$6$salt$hash:19000:0:99999:7:::\n"


class ConvertTest(unittest.TestCase):
    """The LDIF of a passwd file."""

    def convert(self, passwd=PASSWD, shadow=SHADOW):
        """Return the LDIF text of the sample files."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "passwd").write_text(passwd, encoding="utf-8")
            (root / "shadow").write_text(shadow, encoding="utf-8")
            code = MODULE.main(
                [
                    "--shadow",
                    str(root / "shadow"),
                    "--base-dn",
                    "dc=example,dc=test",
                    "--mail-domain",
                    "example.test",
                    "--mail-host",
                    "mail.example.test",
                    str(root / "passwd"),
                    str(root / "ldif"),
                ]
            )
            self.assertEqual(code, 0)
            return (root / "ldif").read_text(encoding="utf-8")

    def entry(self, ldif, user):
        """Return the lines of one entry."""
        for block in ldif.split("\n\n"):
            if block.startswith("dn: uid=" + user + ","):
                return block.splitlines()
        raise AssertionError("no entry for " + user)

    def test_user_with_shadow(self):
        """A normal user gets names, phones, mail and the shadow data."""
        lines = self.entry(self.convert(), "alice")
        for expected in (
            "dn: uid=alice,ou=People,dc=example,dc=test",
            "cn: Alice Maria Example",
            "givenName: Alice Maria",
            "sn: Example",
            "roomNumber: R1",
            "telephoneNumber: 555-1",
            "homePhone: 555-2",
            "mail: alice@example.test",
            "mailRoutingAddress: alice@mail.example.test",
            "objectClass: inetLocalMailRecipient",
            "objectClass: posixAccount",
            "objectClass: shadowAccount",
            "userPassword: {crypt}$6$salt$hash",
            "shadowLastChange: 19000",
            "shadowMax: 99999",
            "shadowWarning: 7",
            "uidNumber: 1001",
            "gidNumber: 1001",
            "homeDirectory: /home/alice",
            "loginShell: /bin/bash",
        ):
            self.assertIn(expected, lines)
        self.assertNotIn("shadowMin: 0", lines)

    def test_system_user_without_password(self):
        """A user below uid 1000 gets no password attribute."""
        lines = self.entry(self.convert(), "daemon")
        passwords = [x for x in lines if x.startswith("userPassword")]
        self.assertEqual(passwords, [])
        self.assertIn("sn: daemon", lines)
        self.assertFalse(any(x.startswith("givenName") for x in lines))

    def test_transliteration(self):
        """Umlauts are replaced as in migrate_passwd.pl."""
        ldif = self.convert()
        self.assertIn("dn: uid=mueller,", ldif)
        self.assertIn("cn: Hans Mueller", ldif)

    def test_missing_shadow_entry(self):
        """Without a shadow entry the passwd field is used."""
        lines = self.entry(self.convert(), "mueller")
        self.assertIn("userPassword: {crypt}x", lines)

    def test_comments_skipped(self):
        """Comments and empty lines make no entry."""
        self.assertEqual(self.convert().count("dn: "), 3)


if __name__ == "__main__":
    unittest.main()
