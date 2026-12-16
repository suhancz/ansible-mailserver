"""Tests of the CNAME handling of lego.

Every zone gets a wildcard CNAME to its own name
(tasks/dns/create_default_cname_records.yml), so a query for
_acme-challenge.<zone> is answered with a CNAME. lego follows a CNAME by
default and would write the TXT record at the zone instead of the challenge
name. The role delegates no challenge by CNAME, so both places where lego gets
its environment turn the support off.

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SETTING = "LEGO_DISABLE_CNAME_SUPPORT"


def read(relative):
    """The text of a file of the repository."""
    return (ROOT / relative).read_text(encoding="utf-8")


class LegoCnameTest(unittest.TestCase):
    """lego does not follow the wildcard CNAME of the zones."""

    def test_the_wildcard_cname_exists(self):
        """The reason for the setting: every zone has a wildcard CNAME."""
        text = read("tasks/dns/create_default_cname_records.yml")
        self.assertIn('name: "*"', text)
        self.assertIn('type: "CNAME"', text)

    def test_the_environment_of_the_deploy_run_turns_it_off(self):
        """The fact lego_environment has the setting with the value true."""
        text = read("tasks/security/ssl.yml")
        self.assertRegex(text, r"'" + SETTING + r"':\s*'true'")

    def test_the_environment_of_the_renewal_turns_it_off(self):
        """The file lego.env of the renewal service has the setting."""
        lines = read("templates/systemd/lego.env.j2").splitlines()
        self.assertIn(SETTING + "=true", lines)

    def test_no_other_value_is_set(self):
        """The setting never appears with another value."""
        for relative in ("tasks/security/ssl.yml", "templates/systemd/lego.env.j2"):
            with self.subTest(file=relative):
                text = read(relative)
                values = re.findall(
                    r"'" + SETTING + r"':\s*'(\w+)'", text
                ) + re.findall(
                    r"^" + SETTING + r"=(\w+)$", text, flags=re.MULTILINE
                )
                self.assertEqual(values, ["true"])


if __name__ == "__main__":
    unittest.main()
