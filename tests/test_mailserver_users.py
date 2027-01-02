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


class OsLoginUsersTest(unittest.TestCase):
    """Tests of the local accounts that the role moves to LDAP."""

    SHELLS = ["/bin/sh", "/bin/bash", "/sbin/nologin", "/usr/bin/false"]
    SHADOW = [
        "alice:$6$salt$hash:19000:0:99999:7:::",
        "bob:!!:19000:0:99999:7:::",
        "carol:*:19000:0:99999:7:::",
        "dave::19000:0:99999:7:::",
        "erin:$6$salt$hash:19000:0:99999:7:::",
        "frank:$6$salt$hash:19000:0:99999:7:::",
        "root:$6$salt$hash:19000:0:99999:7:::",
        "svc:$6$salt$hash:19000:0:99999:7:::",
        "gina:$6$salt$hash:19000:0:99999:7:::",
        "Bad_Name:$6$salt$hash:19000:0:99999:7:::",
    ]
    PASSWD = {
        "alice": ["x", "1000", "1000", "Alice", "/home/alice", "/bin/bash"],
        "bob": ["x", "1001", "1001", "", "/home/bob", "/bin/bash"],
        "carol": ["x", "1002", "1002", "", "/home/carol", "/bin/bash"],
        "dave": ["x", "1003", "1003", "", "/home/dave", "/bin/bash"],
        "erin": ["x", "1004", "1004", "", "/home/erin", "/sbin/nologin"],
        "frank": ["x", "999", "999", "", "/home/frank", "/bin/bash"],
        "root": ["x", "0", "0", "", "/root", "/bin/bash"],
        "svc": ["x", "1005", "1005", "", "/srv", "/usr/bin/other"],
        "gina": ["x", "1006", "1006", "", "/home/gina", "/bin/sh"],
        "Bad_Name": ["x", "1007", "1007", "", "/home/b", "/bin/bash"],
    }

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def run_filter(self, uid_min=1000, uid_max=60000, skip=None):
        """Run the filter on the accounts above."""
        return self.module.mailserver_os_login_users(
            self.PASSWD, self.SHADOW, self.SHELLS, [uid_min, uid_max], skip
        )

    def test_only_accounts_with_range_shell_and_password_count(self):
        """Locked, empty, nologin, system, root and unlisted shells are out."""
        self.assertEqual(["alice", "gina"], self.run_filter())

    def test_the_range_comes_from_the_arguments(self):
        """A lower UID_MIN lets the account 999 in; a lower UID_MAX keeps 1006 out."""
        self.assertEqual(["alice", "frank", "gina"], self.run_filter(uid_min=500))
        self.assertEqual(["alice"], self.run_filter(uid_max=1005))

    def test_skipped_names_are_left_out(self):
        """The users of the role and the accounts of the directory stay."""
        self.assertEqual(["gina"], self.run_filter(skip=["alice"]))

    def test_an_invalid_username_is_left_out(self):
        """A name that is not a username of the role is not converted."""
        self.assertNotIn("Bad_Name", self.run_filter())


class PluginTest(unittest.TestCase):
    """Tests of the plugin itself."""

    def test_the_plugin_names_its_filters(self):
        """The three filters are registered."""
        self.assertEqual(
            [
                "mailserver_effective_users",
                "mailserver_os_login_users",
                "mailserver_raw_usernames",
            ],
            sorted(load_filter().FilterModule().filters()),
        )


if __name__ == "__main__":
    unittest.main()
