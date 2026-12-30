"""Unit tests of filter_plugins/mailserver_lists.py (run in the CI container)."""

import importlib.util
import pathlib
import unittest

FILTER = (
    pathlib.Path(__file__).resolve().parents[1]
    / "filter_plugins"
    / "mailserver_lists.py"
)


def load_filter():
    """Load the filter plugin as a module."""
    spec = importlib.util.spec_from_file_location("mailserver_lists", FILTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class UserhostDomainsTest(unittest.TestCase):
    """Tests of the domains of the user web sites."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_without_mail_domains_only_the_main_domain(self):
        """The main domain alone, in lowercase, without settings."""
        self.assertEqual(
            {"example.org": {}},
            self.module.mailserver_userhost_domains(None, "Example.ORG"),
        )
        self.assertEqual(
            {"example.org": {}},
            self.module.mailserver_userhost_domains([], "example.org"),
        )

    def test_family_domains_keep_their_surname(self):
        """A domain with a surname has it as setting, the others have none."""
        domains = [
            {"name": "Example.net", "style": "username"},
            {"name": "smith.test", "style": "givenname", "surname": "Smith"},
        ]
        self.assertEqual(
            {
                "example.org": {},
                "example.net": {},
                "smith.test": {"surname": "Smith"},
            },
            self.module.mailserver_userhost_domains(domains, "example.org"),
        )

    def test_a_later_entry_replaces_an_earlier_one(self):
        """The main domain in mail_domains replaces the default entry."""
        domains = [{"name": "example.org", "surname": "Smith"}]
        self.assertEqual(
            {"example.org": {"surname": "Smith"}},
            self.module.mailserver_userhost_domains(domains, "example.org"),
        )


class DuplicateTest(unittest.TestCase):
    """Tests of the duplicates."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_duplicates_once_each_in_order(self):
        """A value that occurs three times is listed once."""
        values = ["a", "b", "c", "b", "a", "b"]
        self.assertEqual(["b", "a"], self.module.mailserver_duplicates(values))

    def test_no_duplicates(self):
        """Different values give an empty list."""
        self.assertEqual([], self.module.mailserver_duplicates(["a", "b"]))


class IpCanonicalTest(unittest.TestCase):
    """Tests of the one form of an IP address."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_spellings_of_one_ipv6_address_are_equal(self):
        """Long, compressed and uppercase forms give the same text."""
        forms = ["fd00:99::1", "fd00:99:0:0:0:0:0:1", "FD00:0099::0001", " fd00:99::1 "]
        self.assertEqual(
            {"fd00:99::1"},
            {self.module.mailserver_ip_canonical(form) for form in forms},
        )

    def test_different_addresses_stay_different(self):
        """Only the spelling is removed, not the difference."""
        self.assertNotEqual(
            self.module.mailserver_ip_canonical("fd00:99::1"),
            self.module.mailserver_ip_canonical("fd00:99::10"),
        )

    def test_an_ipv4_address_stays(self):
        """A dotted address has one form."""
        self.assertEqual("10.99.0.2", self.module.mailserver_ip_canonical("10.99.0.2"))

    def test_a_text_that_is_no_address_stays(self):
        """The check for repeated addresses still sees it, as it is."""
        self.assertEqual("nonsense", self.module.mailserver_ip_canonical(" nonsense"))


class VpnClientsTest(unittest.TestCase):
    """Tests of the VPN clients of the users."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_a_user_without_a_vpn_list_is_one_client(self):
        """The client is named after the user, who is the owner."""
        self.assertEqual(
            [{"name": "alice", "owner": "alice"}],
            self.module.mailserver_vpn_clients([{"name": "alice"}]),
        )

    def test_a_vpn_list_gives_one_client_for_each_entry(self):
        """The entries are the clients, the user owns them, the order stays."""
        users = [
            {"name": "alice"},
            {
                "name": "bob",
                "vpn": [{"name": "phone"}, {"name": "laptop", "cidr": "x"}],
            },
        ]
        self.assertEqual(
            [
                {"name": "alice", "owner": "alice"},
                {"name": "phone", "owner": "bob"},
                {"name": "laptop", "owner": "bob"},
            ],
            self.module.mailserver_vpn_clients(users),
        )

    def test_an_empty_vpn_list_gives_no_client(self):
        """A user who sets an empty list has no client at all."""
        self.assertEqual(
            [], self.module.mailserver_vpn_clients([{"name": "bob", "vpn": []}])
        )


class NextIdTest(unittest.TestCase):
    """Tests of the number for a new user."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_nothing_taken_gives_the_minimum(self):
        """The first number is the minimum of the range."""
        self.assertEqual(1000, self.module.mailserver_next_id([], {}, {}))
        self.assertEqual(1000, self.module.mailserver_next_id(None, None, None))

    def test_the_number_is_above_every_taken_one(self):
        """Users and groups of the directory and of the local tables count."""
        entries = [
            {"dn": "uid=a", "uidNumber": "1001", "gidNumber": "1001"},
            {"dn": "cn=g", "gidNumber": "1010"},
            {"dn": "cn=none"},
        ]
        passwd = {"b": ["x", "1003", "1012", "B", "/home/b", "/bin/bash"], "c": None}
        groups = {"b": ["x", "1012", ""], "wheel": ["x", "10", "a"]}
        self.assertEqual(1013, self.module.mailserver_next_id(entries, passwd, groups))

    def test_numbers_out_of_the_range_are_ignored(self):
        """System accounts, nobody and the fixed numbers of the role stay out."""
        entries = [
            {"uidNumber": "60053", "gidNumber": "60053"},
            {"gidNumber": "60054"},
            {"uidNumber": "65534"},
        ]
        passwd = {"root": ["x", "0", "0"], "svc": ["x", "201", "201"]}
        self.assertEqual(1000, self.module.mailserver_next_id(entries, passwd, {}))

    def test_values_may_be_lists_or_text(self):
        """The directory returns a text, or a list when there are several."""
        entries = [{"uidNumber": ["1005", "1002"], "gidNumber": "x"}]
        self.assertEqual(1006, self.module.mailserver_next_id(entries, {}, {}))

    def test_another_range(self):
        """A minimum and a maximum other than the defaults are used."""
        self.assertEqual(5000, self.module.mailserver_next_id([], {}, {}, minimum=5000))
        with self.assertRaises(ValueError):
            self.module.mailserver_next_id(
                [{"uidNumber": "2000"}], {}, {}, minimum=1000, maximum=2000
            )


class UidOwnersTest(unittest.TestCase):
    """Tests of the accounts that have a user number."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_directory_entries_and_local_accounts_are_found(self):
        """Both sources count, each name once, sorted."""
        entries = [
            {"dn": "uid=b,ou=people", "uid": "b", "uidNumber": "4711"},
            {"dn": "uid=c,ou=people", "uid": "c", "uidNumber": "4712"},
            {"dn": "cn=g,ou=groups", "gidNumber": "4711"},
        ]
        passwd = {"a": ["x", "4711", "4711"], "b": ["x", "4711", "4711"], "z": None}
        self.assertEqual(
            ["a", "b"], self.module.mailserver_uid_owners(entries, passwd, 4711)
        )

    def test_a_number_that_nobody_has(self):
        """The list is empty."""
        entries = [{"uid": "b", "uidNumber": "1"}]
        self.assertEqual([], self.module.mailserver_uid_owners(entries, {}, 4711))
        self.assertEqual([], self.module.mailserver_uid_owners(None, None, 4711))

    def test_an_entry_without_a_uid_is_named_by_its_dn(self):
        """The dn tells which entry it is."""
        entries = [{"dn": "cn=odd,dc=x", "uidNumber": "4711"}]
        self.assertEqual(
            ["cn=odd,dc=x"], self.module.mailserver_uid_owners(entries, {}, 4711)
        )


class InstalledFromTest(unittest.TestCase):
    """Tests of the packages with a matching release."""

    PACKAGES = {
        "old": [{"release": "1.el7", "version": "1"}],
        "new": [{"release": "2.el8", "version": "2"}],
        "both": [{"release": "2.el8"}, {"release": "1.el7.centos"}],
        "other": [{"release": "1.fc40"}],
    }

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_the_matching_candidates_in_their_order(self):
        """A candidate counts when any installed copy matches."""
        self.assertEqual(
            ["both", "old"],
            self.module.mailserver_installed_from(
                self.PACKAGES, ["both", "new", "missing", "old"], "[.]el7"
            ),
        )

    def test_nothing_installed_gives_an_empty_list(self):
        """Candidates that are not installed are not listed."""
        self.assertEqual(
            [], self.module.mailserver_installed_from({}, ["old"], "[.]el7")
        )

    def test_only_candidates_are_listed(self):
        """An installed package that is no candidate is left alone."""
        self.assertEqual(
            [], self.module.mailserver_installed_from(self.PACKAGES, ["new"], "[.]el7")
        )

    def test_the_plugin_names_its_filters(self):
        """The seven filters are registered."""
        self.assertEqual(
            [
                "mailserver_duplicates",
                "mailserver_installed_from",
                "mailserver_ip_canonical",
                "mailserver_next_id",
                "mailserver_uid_owners",
                "mailserver_userhost_domains",
                "mailserver_vpn_clients",
            ],
            sorted(self.module.FilterModule().filters()),
        )


if __name__ == "__main__":
    unittest.main()
