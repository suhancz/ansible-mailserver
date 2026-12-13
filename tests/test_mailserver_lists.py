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
        """The two filters are registered."""
        self.assertEqual(
            ["mailserver_installed_from", "mailserver_userhost_domains"],
            sorted(self.module.FilterModule().filters()),
        )


if __name__ == "__main__":
    unittest.main()
