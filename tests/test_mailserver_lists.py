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
        """The four filters are registered."""
        self.assertEqual(
            [
                "mailserver_duplicates",
                "mailserver_installed_from",
                "mailserver_userhost_domains",
                "mailserver_vpn_clients",
            ],
            sorted(self.module.FilterModule().filters()),
        )


if __name__ == "__main__":
    unittest.main()
