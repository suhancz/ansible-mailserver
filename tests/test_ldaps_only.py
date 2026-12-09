"""Tests that the role connects to the directory server over LDAPS.

The Let's Encrypt certificate is in the directory server (tasks/ldap/
certificate.yml), so the clients that the role sets up or runs use ldaps://
and check the certificate. The tests read the files of the role; nothing
runs:

- no active line of tasks/, templates/, files/, defaults/, vars/ or handlers/
  has a plain ldap:// URL, except the ones in ALLOWED, each with its reason
  (there are none now). The ldap:/// of an ACI (userdn = "ldap:///uid=...")
  is not a connection and does not count;
- every entry of ALLOWED is still there, so a fixed exception is removed;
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
ALLOWED = set()


def active_lines():
    for directory in DIRECTORIES:
        for path in sorted((ROOT / directory).rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for number, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                if stripped.startswith(("#", ";")):
                    continue
                yield path.relative_to(ROOT).as_posix(), number, line


class PlainUrlPatternTest(unittest.TestCase):
    def test_plain_urls_match(self):
        for line in (
            "URI ldap://localhost",
            "server_uri: ldap://127.0.0.1/",
            "-H ldap://{{ mailserver_domain }}:389",
        ):
            with self.subTest(line=line):
                self.assertTrue(PLAIN_URL.search(line))

    def test_aci_and_secure_urls_do_not_match(self):
        for line in (
            'userdn = "ldap:///uid=bob,ou=people,dc=example,dc=org"',
            "URI ldaps://example.org",
            "uri = ldapi://%2Frun%2Fslapd.socket",
        ):
            with self.subTest(line=line):
                self.assertIsNone(PLAIN_URL.search(line))


class LdapsOnlyTest(unittest.TestCase):
    def test_no_plain_ldap_url_outside_the_allowed_ones(self):
        found = [
            "{}:{}: {}".format(name, number, line.strip())
            for name, number, line in active_lines()
            if PLAIN_URL.search(line)
            and not any(
                name == allowed_name and allowed_text in line
                for allowed_name, allowed_text in ALLOWED
            )
        ]
        self.assertEqual([], found)

    def test_every_allowed_exception_still_exists(self):
        lines = list(active_lines())
        for name, text in ALLOWED:
            with self.subTest(file=name):
                self.assertTrue(
                    any(n == name and text in line for n, _, line in lines)
                )

    def test_the_ldap_tool_uses_ldaps(self):
        text = (ROOT / "tasks/ldap/run_ldap_tool.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("      - -H\n", text)
        self.assertIn('"ldaps://{{ mailserver_domain }}"', text)
        self.assertNotIn("      - -h\n", text)

    def test_the_postfix_tables_use_ldaps_and_check_the_certificate(self):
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
        text = (ROOT / "tasks/kolab/main.yml").read_text(encoding="utf-8")
        task = text.index("name: Set the domains of the main domain LDAP entry")
        self.assertLess(text.index("ldap/certificate.yml"), task)
        self.assertLess(text.index("ldap/tls_clients.yml"), task)
        after = text[task:]
        self.assertIn('server_uri: "ldaps://{{ mailserver_domain }}/"', after)
        self.assertIn("LDAPTLS_CACERT: \"{{ ldap_tls_ca_file }}\"", after)
        self.assertIn("LDAPTLS_REQCERT: \"{{ ldap_tls_reqcert }}\"", after)


if __name__ == "__main__":
    unittest.main()
