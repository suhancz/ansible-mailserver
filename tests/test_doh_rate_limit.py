"""The DoH rate limit of DNSDist and the list of the sources it never limits."""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(relative):
    """Return the text of a file of the role."""
    return (ROOT / relative).read_text(encoding="utf-8")


class DohRateLimitRuleTest(unittest.TestCase):
    """The rule is for DoH only and comes before every routing rule."""

    def setUp(self):
        self.text = read("templates/dnsdist/dnsdist.conf.j2")

    def test_the_rule_drops_the_excess_of_doh_queries_only(self):
        """Port 53 is not limited: the selector names the DoH protocol."""
        self.assertIn("IncomingProtocolRule('DoH')", self.text)
        self.assertIn("MaxQPSIPRule({{ dns_over_https_rate_limit | int }})", self.text)
        self.assertIn("DropAction())", self.text)

    def test_the_exempt_sources_are_checked_before_the_rate(self):
        """An exempt source is never counted: the rate comes last."""
        rule = self.text.index("IncomingProtocolRule('DoH')")
        line = self.text[rule : self.text.index("\n", rule)]
        self.assertLess(line.index("doh_unlimited)"), line.index("MaxQPSIPRule"))
        self.assertLess(line.index("doh_unlimited_dyn)"), line.index("MaxQPSIPRule"))

    def test_the_rule_comes_before_the_routing_rules(self):
        """The first matching action decides, so the limit has to be first."""
        rule = self.text.index("IncomingProtocolRule('DoH')")
        first_routing = self.text.index("addAction(AndRule({NotRule(NetmaskGroupRule")
        self.assertLess(rule, first_routing)

    def test_the_limit_is_on_by_default_and_can_be_switched_off(self):
        """The default is 10 per second, and the rule exists only above 0."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertEqual(defaults["dns_over_https_rate_limit"], 10)
        self.assertEqual(defaults["dns_over_https_unlimited_extra"], [])
        self.assertIn("dns_over_https_rate_limit | int > 0", self.text)

    def test_the_file_of_dyndns_sync_is_read_again_and_a_bad_line_is_skipped(self):
        """DNSDist reads the address file again and survives a bad line."""
        self.assertIn("io.open('{{ dyndns_addresses_file }}', 'r')", self.text)
        self.assertIn("doh_unlimited_dyn:clear()", self.text)
        self.assertIn(
            "pcall(function() doh_unlimited_dyn:addMask(line) end)", self.text
        )
        self.assertIn("if file == nil then", self.text)


if __name__ == "__main__":
    unittest.main()
