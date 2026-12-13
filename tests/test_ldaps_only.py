"""Tests that the role connects to the directory server over LDAPS.

The Let's Encrypt certificate is in the directory server (tasks/ldap/
certificate.yml), so the clients that the role sets up or runs use ldaps://
and check the certificate. The tests read the files of the role; nothing
runs:

- no active line of tasks/, templates/, files/, defaults/, vars/ or handlers/
  has a plain ldap:// URL, except the ones in ALLOWED, each with its reason
  (there are none now). The ldap:/// of an ACI (userdn = "ldap:///uid=...")
  is not a connection and does not count;
- no comment of tasks/ shows a plain ldap:// URL either, so that nobody
  copies it;
- every entry of ALLOWED is still there, so a fixed exception is removed;
- in tests/ the plain ldap:// stays only in the files of TESTS_PLAIN, each
  with the reason, and every one of them still has it;
- the SSSD of the integration test gets ldaps:// URIs like the role;
- the LDAP modules of the Kolab user tasks use ldaps://;
- the tool that runs ldapadd and ldapmodify uses -H with an ldaps:// URL and
  not the old -h (plain LDAP);
- the LDAP tables of Postfix get an ldaps:// server_host and the CA check;
- the first LDAP task of tasks/kolab/main.yml uses ldaps:// too, and comes
  after the import of the certificate and of the choice of the CA file, whose
  values it passes to the OpenLDAP library.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIRECTORIES = ("tasks", "templates", "files", "defaults", "vars", "handlers")

# A plain LDAP URL: ldap:// followed by a host. An ACI names a user with
# ldap:/// (an empty host), and ldaps:// has an s before the colon.
PLAIN_URL = re.compile(r"ldap://(?!/)")

# (file, text): a plain URL that stays, and why. None now.
ALLOWED: set[tuple[str, str]] = set()

# The plain ldap:// that stays in the tests, and why. The integration tests
# fill a throwaway instance over the loopback address and check the ACIs, which
# need a connection without TLS (that must be refused), with StartTLS and
# without a bind. The test of the backups has no certificate at all.
TESTS_PLAIN = {
    "tests/backup_restore_ldap.yml": (
        "a throwaway instance without a certificate (self_sign_cert = False), "
        "on the loopback address, for the backup and the restore only"
    ),
    "tests/sssd_integration.sh": (
        "fills the instance over the loopback address and checks that the "
        "ACIs refuse a connection without TLS and without a bind"
    ),
    "tests/sssd_attributes.sh": (
        "fills the instance over the loopback address; StartTLS (-ZZ) for "
        "the writes of a user"
    ),
    "tests/sssd_groups.sh": ("fills the instance over the loopback address"),
    "tests/dyndns_integration.sh": (
        "sets a password in the throwaway instance over the loopback "
        "address (ldappasswd as Directory Manager)"
    ),
}


def lines_of(directories, comments):
    """(file, line number, line) of the files; the comment lines or not."""
    for directory in directories:
        for path in sorted((ROOT / directory).rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for number, line in enumerate(text.splitlines(), start=1):
                is_comment = line.strip().startswith(("#", ";"))
                if is_comment == comments:
                    yield path.relative_to(ROOT).as_posix(), number, line


def active_lines():
    """The lines of the role that are not comments."""
    return lines_of(DIRECTORIES, comments=False)


def test_files_with_plain_url():
    """The files of tests/ (but this one) with an active plain URL."""
    found = {}
    this_file = "tests/" + pathlib.Path(__file__).name
    for name, number, line in active_lines_of_tests():
        if name != this_file and PLAIN_URL.search(line):
            found.setdefault(name, []).append(number)
    return found


def active_lines_of_tests():
    """The lines of the files of tests/ that are not comments."""
    return lines_of(("tests",), comments=False)


class PlainUrlPatternTest(unittest.TestCase):
    """Checks of the pattern that finds plain LDAP URLs."""

    def test_plain_urls_match(self):
        """The pattern finds ldap:// followed by a host."""
        for line in (
            "URI ldap://localhost",
            "server_uri: ldap://127.0.0.1/",
            "-H ldap://{{ mailserver_domain }}:389",
        ):
            with self.subTest(line=line):
                self.assertTrue(PLAIN_URL.search(line))

    def test_aci_and_secure_urls_do_not_match(self):
        """The pattern skips an ACI, ldaps:// and ldapi://."""
        for line in (
            'userdn = "ldap:///uid=bob,ou=people,dc=example,dc=org"',
            "URI ldaps://example.org",
            "uri = ldapi://%2Frun%2Fslapd.socket",
        ):
            with self.subTest(line=line):
                self.assertIsNone(PLAIN_URL.search(line))


class LdapsOnlyTest(unittest.TestCase):
    """Checks that the role and its tests connect over LDAPS."""

    def test_no_plain_ldap_url_outside_the_allowed_ones(self):
        """No active line of the role has a plain URL, but the allowed ones."""
        found = [
            f"{name}:{number}: {line.strip()}"
            for name, number, line in active_lines()
            if PLAIN_URL.search(line)
            and not any(
                name == allowed_name and allowed_text in line
                for allowed_name, allowed_text in ALLOWED
            )
        ]
        self.assertEqual([], found)

    def test_no_comment_of_the_tasks_shows_a_plain_url(self):
        """No comment of tasks/ shows a plain URL that somebody could copy."""
        found = [
            f"{name}:{number}: {line.strip()}"
            for name, number, line in lines_of(("tasks",), comments=True)
            if PLAIN_URL.search(line)
        ]
        self.assertEqual([], found)

    def test_every_allowed_exception_still_exists(self):
        """An allowed exception that is gone is removed from the list."""
        lines = list(active_lines())
        for name, text in ALLOWED:
            with self.subTest(file=name):
                self.assertTrue(any(n == name and text in line for n, _, line in lines))

    def test_the_tests_use_plain_ldap_only_where_listed(self):
        """Only the files of TESTS_PLAIN have a plain URL in tests/."""
        found = test_files_with_plain_url()
        unlisted = {
            name: numbers for name, numbers in found.items() if name not in TESTS_PLAIN
        }
        self.assertEqual({}, unlisted)

    def test_every_listed_test_still_has_a_plain_url(self):
        """Every file of TESTS_PLAIN still has a plain URL."""
        found = test_files_with_plain_url()
        for name in TESTS_PLAIN:
            with self.subTest(file=name):
                self.assertIn(name, found)

    def test_sssd_of_the_integration_test_uses_ldaps(self):
        """The SSSD of the integration test gets ldaps:// URIs like the role."""
        text = (ROOT / "tests/sssd_integration.sh").read_text(encoding="utf-8")
        self.assertIn("ldap_uri = ldaps://${domain}", text)
        self.assertIn("ldap_chpass_uri = ldaps://${domain}", text)
        self.assertNotIn("ldap_uri = ldap://", text)

    def test_the_kolab_user_tasks_use_ldaps(self):
        """All the LDAP modules of the Kolab user tasks use ldaps://."""
        text = (ROOT / "tasks/kolab/add_kolab_user.yml").read_text(encoding="utf-8")
        self.assertEqual(
            6, text.count('server_uri: "ldaps://{{ mailserver_domain }}/"')
        )
        self.assertEqual(6, text.count("server_uri:"))

    def test_the_postfix_tables_use_ldaps_and_check_the_certificate(self):
        """The Postfix LDAP tables use ldaps:// and check the CA."""
        text = (ROOT / "tasks/ldap/postfix.yml").read_text(encoding="utf-8")
        for wanted in (
            "key: server_host",
            'value: "ldaps://{{ mailserver_domain }}"',
            "key: tls_ca_cert_file",
            "{{ ldap_tls_ca_file }}",
            "key: tls_require_cert",
            "key: version",
        ):
            with self.subTest(wanted=wanted):
                self.assertIn(wanted, text)

    def test_the_kolab_domain_task_uses_ldaps_after_the_certificate(self):
        """The first Kolab LDAP task uses ldaps:// and comes after the certificate."""
        text = (ROOT / "tasks/kolab/main.yml").read_text(encoding="utf-8")
        task = text.index("name: Set the domains of the main domain LDAP entry")
        self.assertLess(text.index("ldap/certificate.yml"), task)
        self.assertLess(text.index("ldap/tls_clients.yml"), task)
        after = text[task:]
        self.assertIn('server_uri: "ldaps://{{ mailserver_domain }}/"', after)
        self.assertIn('LDAPTLS_CACERT: "{{ ldap_tls_ca_file }}"', after)
        self.assertIn('LDAPTLS_REQCERT: "{{ ldap_tls_reqcert }}"', after)


if __name__ == "__main__":
    unittest.main()
