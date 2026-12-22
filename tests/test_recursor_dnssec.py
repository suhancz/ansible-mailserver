"""Tests of the DNSSEC setting of the PowerDNS recursor.

The recursor validates by default and forwards the zones of this server to
the local pdns. In the container job the test names could not be proven
unsigned (no route to the root), so the recursor and DNSDist answered SERVFAIL
with extended error 12 (NSEC Missing). The container test sets a negative
trust anchor for every test domain in tests/extra_vars.yml; the role does not
set one, because it is not known whether a real server needs it
(todo/release.md). Other options are tested later (todo/ci.md).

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
    """The negative trust anchors of the container test, none in the role."""

    def test_the_role_sets_no_dnssec_option(self):
        """The defaults leave the validation at the default of the tool."""
        config = load("defaults/main.yml")["recursor_config"]
        self.assertNotIn("dnssec", config)
        self.assertEqual(load("defaults/main.yml")["recursor_config_extra"], {})

    def test_the_container_test_has_an_anchor_for_every_domain(self):
        """Every test domain is an anchor, with a reason."""
        variables = load("tests/extra_vars.yml")
        extra = variables["recursor_config_extra"]
        anchors = extra["dnssec"]["negative_trustanchors"]
        domains = [variables["mailserver_domain"]] + variables["custom_domains"]
        self.assertEqual(sorted(anchor["name"] for anchor in anchors), sorted(domains))
        self.assertTrue(all(anchor["reason"] for anchor in anchors))

    def test_the_container_test_keeps_answers_for_the_least_time(self):
        """Boulder asks the recursor after the challenge records are written.

        An answer from before (the wildcard SPF record, NXDOMAIN, no TXT
        record) must not outlive the records: 15 seconds is the least that
        the recursor accepts for recordcache.max_ttl.
        """
        extra = load("tests/extra_vars.yml")["recursor_config_extra"]
        self.assertEqual(extra["recordcache"]["max_ttl"], 15)
        self.assertEqual(extra["recordcache"]["max_negative_ttl"], 15)
        self.assertEqual(extra["packetcache"]["ttl"], 15)
        self.assertEqual(extra["packetcache"]["negative_ttl"], 15)

    def test_the_test_domains_are_not_example_domains(self):
        """Boulder refuses names under a TLD that is not public and under example."""
        variables = load("tests/extra_vars.yml")
        domains = [variables["mailserver_domain"]] + variables["custom_domains"]
        for domain in domains:
            with self.subTest(domain=domain):
                labels = domain.split(".")
                self.assertIn(labels[-1], ("org", "net", "com", "info"))
                self.assertNotIn("example", labels)


if __name__ == "__main__":
    unittest.main()
