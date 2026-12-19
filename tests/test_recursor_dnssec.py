"""Tests of the DNSSEC setting of the PowerDNS recursor.

The recursor validates by default and forwards the zones of this server to
the local pdns. In the container job the test names under the TLD test could
not be proven unsigned (no route to the root), so the recursor and DNSDist
answered SERVFAIL with extended error 12 (NSEC Missing). The container test
sets a negative trust anchor for test in tests/extra_vars.yml; the role does not set
one, because it is not known whether a real server needs it (todo/release.md).
Other options are tested later (todo/ci.md).

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(relative):
    """The YAML of a file of the repository."""
    path = ROOT / relative
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class RecursorDnssecTest(unittest.TestCase):
    """The negative trust anchor of the container test, none in the role."""

    def test_the_role_sets_no_dnssec_option(self):
        """The defaults leave the validation at the default of the tool."""
        config = load("defaults/main.yml")["recursor_config"]
        self.assertNotIn("dnssec", config)
        self.assertEqual(load("defaults/main.yml")["recursor_config_extra"], {})

    def test_the_container_test_has_an_anchor_for_its_tld(self):
        """All test names end in .test, so one anchor covers them."""
        extra = load("tests/extra_vars.yml")["recursor_config_extra"]
        anchors = extra["dnssec"]["negative_trustanchors"]
        self.assertEqual([anchor["name"] for anchor in anchors], ["test"])
        self.assertTrue(all(anchor["reason"] for anchor in anchors))

    def test_the_test_domains_are_under_that_tld(self):
        """A test domain outside .test would not be covered by the anchor."""
        variables = load("tests/extra_vars.yml")
        domains = [variables["mailserver_domain"]] + variables["custom_domains"]
        for domain in domains:
            with self.subTest(domain=domain):
                self.assertTrue(domain.endswith(".test"))


if __name__ == "__main__":
    unittest.main()
