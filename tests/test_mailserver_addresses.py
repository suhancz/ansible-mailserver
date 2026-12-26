"""Unit tests of filter_plugins/mailserver_addresses.py (run in the CI container).

The cases of the first tests are the ones of tests/normalize_users.yml (the play
that runs tasks/misc/generate_addresses.yml); here they run without Ansible.
"""

import importlib.util
import pathlib
import unicodedata
import unittest

FILTER = (
    pathlib.Path(__file__).resolve().parents[1]
    / "filter_plugins"
    / "mailserver_addresses.py"
)

DOMAINS = [
    {"name": "example.org", "style": "username"},
    {"name": "example.net", "style": "username"},
    {"name": "smith.example", "style": "givenname", "surname": "Smith"},
    {"name": "smith.test", "style": "givenname", "surname": "Smith"},
    {"name": "other.example", "style": "givenname.surname"},
]

USERS = [
    {
        "firstname": "Alice",
        "surname": "Smith",
        "name": "ali",
        "display_name": "Ali S.",
        "aliases": ["info@smith.test"],
    },
    {"firstname": "Éva", "surname": "Nagy", "name": "enagy"},
    {
        "firstname": "Zoë",
        "surname": "Kiss",
        "name": "zoekiss",
        "name_input": "Zoe Kiss",
    },
    {
        "firstname": "Péter",
        "surname": "Kiss",
        "name": "cica",
        "name_input": "Cica",
    },
]


def load_filter():
    """Load the filter plugin as a module."""
    spec = importlib.util.spec_from_file_location("mailserver_addresses", FILTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ascii_names(texts):
    """Stand in for files/misc/ascii_name.py: plain lowercase Latin letters."""
    result = {}
    for text in texts:
        plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore")
        result[text] = plain.decode().lower().replace(" ", "").replace("'", "")
    return result


class AddressTest(unittest.TestCase):
    """Tests of the addresses and display names."""

    def setUp(self):
        """Load the filter and work out the addresses of the users."""
        self.module = load_filter()
        inputs = self.module.mailserver_address_inputs(USERS, "", DOMAINS)
        self.names = ascii_names(inputs)
        self.users = self.module.mailserver_addresses(
            USERS, self.names, "example.org", "", DOMAINS
        )

    def test_the_names_to_convert(self):
        """Names, their words and the surnames of the domains, once each."""
        self.assertEqual(
            ["Alice", "Smith", "Éva", "Nagy", "Zoë", "Kiss", "Péter"],
            self.module.mailserver_address_inputs(USERS, "", DOMAINS),
        )

    def test_the_names_include_words_and_the_defaults(self):
        """A name of several words gives its words, the defaults come last."""
        users = [{"firstname": "Mary Ann", "surname": "", "name": "m"}]
        domains = [{"name": "a.test", "surname": "Jones"}]
        self.assertEqual(
            ["Mary Ann", "Mary", "Ann", "Smith", "Jones"],
            self.module.mailserver_address_inputs(users, "Smith", domains),
        )

    def test_the_addresses_of_the_first_user(self):
        """The primary address, the generated ones and the aliases, in order."""
        user = self.users[0]
        self.assertEqual("ali@example.org", user["primary_address"])
        self.assertEqual(
            [
                "ali@example.org",
                "ali@example.net",
                "alice@smith.example",
                "alice@smith.test",
                "alice.smith@other.example",
                "info@smith.test",
            ],
            user["all_addresses"],
        )
        self.assertEqual(
            [
                "ali@example.org",
                "ali@example.net",
                "alice@smith.example",
                "alice@smith.test",
                "alice.smith@other.example",
            ],
            user["generated_aliases"],
        )

    def test_a_family_domain_is_only_for_its_surname(self):
        """Éva Nagy gets no address in the domains of the Smith family."""
        self.assertEqual(
            ["enagy@example.org", "enagy@example.net", "eva.nagy@other.example"],
            self.users[1]["all_addresses"],
        )

    def test_the_display_names_of_the_first_user(self):
        """The nickname for the username addresses, the full name otherwise."""
        names = self.users[0]["address_display_names"]
        self.assertEqual("Ali S.", self.users[0]["display_name"])
        self.assertEqual("Ali S.", names["ali@example.org"])
        self.assertEqual("Ali S.", names["ali@example.net"])
        self.assertEqual("Alice Smith", names["alice@smith.example"])
        self.assertEqual("Alice Smith", names["alice@smith.test"])
        self.assertEqual("Alice Smith", names["alice.smith@other.example"])

    def test_official_and_nickname_display_names(self):
        """The full name where the address looks official, else the nickname."""
        self.assertEqual("Éva Nagy", self.users[1]["display_name"])
        self.assertEqual("Zoë Kiss", self.users[2]["display_name"])
        self.assertEqual("Cica", self.users[3]["display_name"])
        self.assertEqual(
            "Péter Kiss",
            self.users[3]["address_display_names"]["peter.kiss@other.example"],
        )

    def test_the_users_are_not_changed_in_place(self):
        """The result is a new list; the keys of the users stay."""
        self.assertNotIn("all_addresses", USERS[0])
        self.assertEqual("Alice", self.users[0]["firstname"])
        self.assertEqual(
            "secret",
            self.module.mailserver_addresses(
                [{"name": "bob", "password": "secret"}], {}, "example.com"
            )[0]["password"],
        )


class WithoutDomainsTest(unittest.TestCase):
    """Tests without mail_domains and of the odd inputs."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_only_the_primary_address_and_the_aliases(self):
        """Without mail_domains nothing is generated."""
        users = [{"name": "bob", "aliases": ["a@x.org"]}]
        result = self.module.mailserver_addresses(users, {}, "example.com")
        self.assertEqual("bob@example.com", result[0]["primary_address"])
        self.assertEqual(["bob@example.com", "a@x.org"], result[0]["all_addresses"])
        self.assertEqual([], result[0]["generated_aliases"])
        self.assertEqual("bob", result[0]["display_name"])

    def test_the_addresses_are_lowercase_and_not_repeated(self):
        """An alias in another case, or the primary one, is not added twice."""
        users = [{"name": "bob", "aliases": ["BOB@example.com", "A@X.org"]}]
        result = self.module.mailserver_addresses(users, {}, "example.com")
        self.assertEqual(["bob@example.com", "a@x.org"], result[0]["all_addresses"])

    def test_a_given_primary_address_is_used(self):
        """primary_address replaces username@domain, in lowercase."""
        users = [{"name": "bob", "primary_address": "Main@Example.org"}]
        result = self.module.mailserver_addresses(users, {}, "example.com")
        self.assertEqual("main@example.org", result[0]["primary_address"])

    def test_the_default_surname_gives_the_family_domain(self):
        """A user without a surname belongs to the default family."""
        domains = [{"name": "smith.test", "style": "givenname", "surname": "Smith"}]
        users = [{"name": "al", "firstname": "Al"}]
        names = {"Al": "al", "Smith": "smith"}
        result = self.module.mailserver_addresses(
            users, names, "example.org", "Smith", domains
        )
        self.assertEqual(
            ["al@example.org", "al@smith.test"], result[0]["all_addresses"]
        )

    def test_conflicts(self):
        """An address of two users is reported once for each later owner."""
        users = [
            {"name": "a", "all_addresses": ["x@y.z", "a@y.z"]},
            {"name": "b", "all_addresses": ["b@y.z", "x@y.z"]},
            {"name": "a", "all_addresses": ["x@y.z"]},
        ]
        self.assertEqual(
            ["x@y.z (a, b)"], self.module.mailserver_address_conflicts(users)
        )

    def test_no_conflicts(self):
        """Different addresses give an empty list."""
        users = [{"name": "a", "all_addresses": ["a@y.z"]}]
        self.assertEqual([], self.module.mailserver_address_conflicts(users))

    def test_the_plugin_names_its_filters(self):
        """The three filters of the role are registered."""
        filters = self.module.FilterModule().filters()
        self.assertEqual(
            [
                "mailserver_address_conflicts",
                "mailserver_address_inputs",
                "mailserver_addresses",
            ],
            sorted(filters),
        )


if __name__ == "__main__":
    unittest.main()
