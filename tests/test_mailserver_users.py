"""Unit tests of filter_plugins/mailserver_users.py (run in the CI container).

The cases are those of tests/normalize_users.yml, the play that runs
tasks/misc/normalize_users.yml; here they run without Ansible.
"""

import importlib.util
import pathlib
import unittest

FILTER = (
    pathlib.Path(__file__).resolve().parents[1]
    / "filter_plugins"
    / "mailserver_users.py"
)


def load_filter():
    """Load the filter plugin as a module."""
    spec = importlib.util.spec_from_file_location("mailserver_users", FILTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RawUsernameTest(unittest.TestCase):
    """Tests of the name that a username is derived from."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_family_mode_uses_the_first_name(self):
        """In family mode the first name is enough."""
        users = [{"firstname": "Ákos", "surname": "Kovács"}, {"firstname": "Mary Ann"}]
        self.assertEqual(
            ["Ákos", "Mary Ann"], self.module.mailserver_raw_usernames(users, True)
        )

    def test_without_family_mode_initial_and_surname(self):
        """Otherwise the first initial and the surname."""
        users = [{"firstname": "Ákos", "surname": "Kovács"}]
        self.assertEqual(["ÁKovács"], self.module.mailserver_raw_usernames(users))

    def test_an_explicit_name_wins(self):
        """A name that the user gave is used as it is."""
        users = [{"name": "Тигрис", "firstname": "Hobbes"}]
        self.assertEqual(["Тигрис"], self.module.mailserver_raw_usernames(users, True))
        self.assertEqual(["Тигрис"], self.module.mailserver_raw_usernames(users))


class EffectiveUserTest(unittest.TestCase):
    """Tests of the effective users."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_the_name_is_lowercase_without_spaces_and_apostrophes(self):
        """Spaces and apostrophes go, the case is lowered."""
        users = [{"firstname": "Mary Ann"}, {"firstname": "O'Neil"}]
        result = self.module.mailserver_effective_users(users, ["Mary Ann", "O'Neil"])
        self.assertEqual(["maryann", "oneil"], [user["name"] for user in result])

    def test_the_given_name_stays_in_name_input(self):
        """name_input is the explicit name, or empty."""
        users = [{"name": "Тигрис", "firstname": "Hobbes"}, {"firstname": "Al"}]
        result = self.module.mailserver_effective_users(users, ["Tigris", "Al"])
        self.assertEqual(["Тигрис", ""], [u["name_input"] for u in result])
        self.assertEqual(["tigris", "al"], [u["name"] for u in result])

    def test_the_other_keys_and_the_input_stay(self):
        """The users are copied, with every other key as it was."""
        users = [{"firstname": "Al", "password": "secret"}]
        result = self.module.mailserver_effective_users(users, ["Al"])
        self.assertEqual("secret", result[0]["password"])
        self.assertNotIn("name_input", users[0])

    def test_a_wrong_number_of_names_is_an_error(self):
        """One converted name for each user is required."""
        with self.assertRaises(ValueError):
            self.module.mailserver_effective_users([{"firstname": "Al"}], [])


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

    def test_the_plugin_names_its_filters(self):
        """The three filters are registered."""
        self.assertEqual(
            [
                "mailserver_duplicates",
                "mailserver_effective_users",
                "mailserver_raw_usernames",
            ],
            sorted(self.module.FilterModule().filters()),
        )


if __name__ == "__main__":
    unittest.main()
