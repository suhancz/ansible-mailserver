"""Unit tests of filter_plugins/dyndns_client.py (run in the CI container)."""

import importlib.util
import pathlib
import unittest
from unittest import mock

FILTER = (
    pathlib.Path(__file__).resolve().parents[1] / "filter_plugins" / "dyndns_client.py"
)

UPSTREAM = '''#!/usr/bin/env python3

import socket

# Defaults used when no command-line argument is supplied.
DEFAULTS = {
    "login": "username",
    "password": "password",
    "dyndns": "mydynamicdns.example.com",
    "url": "https://www.example.com/poweradmin",
}

url = DEFAULTS["url"]
ip_lookup_url = url + "/addons/clientip.php"
verbose = 1
'''

KWARGS = {
    "login": "bob",
    "password": "s3cret",
    "url": "https://dyndns.example.net",
    "lookup_url": "https://clientip.example.net",
}


def load_filter():
    """Load the filter plugin as a module."""
    spec = importlib.util.spec_from_file_location("dyndns_client", FILTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(text):
    """Run the script text and return its variables."""
    namespace = {"__name__": "client"}
    exec(text, namespace)  # pylint: disable=exec-used
    return namespace


class DyndnsClientTest(unittest.TestCase):
    """Tests of the replaced values."""

    def setUp(self):
        """Load the filter."""
        self.module = load_filter()

    def test_the_values_are_replaced(self):
        """The DEFAULTS and the lookup address are the ones of the server."""
        text = self.module.dyndns_client(
            UPSTREAM, hostname="phone.bob.dyndns.example.net", **KWARGS
        )
        variables = run(text)
        self.assertEqual(
            {
                "login": "bob",
                "password": "s3cret",
                "dyndns": "phone.bob.dyndns.example.net",
                "url": "https://dyndns.example.net",
            },
            variables["DEFAULTS"],
        )
        self.assertEqual("https://clientip.example.net", variables["ip_lookup_url"])

    def test_the_rest_of_the_script_stays(self):
        """Only the DEFAULTS block and the lookup line differ."""
        text = self.module.dyndns_client(UPSTREAM, hostname="a.b.c", **KWARGS)
        self.assertTrue(text.startswith("#!/usr/bin/env python3\n\nimport socket\n"))
        self.assertIn("\nurl = DEFAULTS[\"url\"]\nip_lookup_url = ", text)
        self.assertTrue(text.endswith("\nverbose = 1\n"))

    def test_the_generic_client_names_the_machine(self):
        """The generic client takes the short lower case name of its machine."""
        text = self.module.dyndns_client(
            UPSTREAM, generic_suffix=".dyndns.example.net", **KWARGS
        )
        with mock.patch("socket.gethostname", return_value="Laptop.local"):
            variables = run(text)
        self.assertEqual("laptop.dyndns.example.net", variables["DEFAULTS"]["dyndns"])

    def test_special_characters_survive(self):
        """Quotes, backslashes, group references and umlauts are kept."""
        password = 'a"b\\c\\1\\g<0>\'dä\n$e{{f}}'
        kwargs = dict(KWARGS, password=password)
        text = self.module.dyndns_client(UPSTREAM, hostname="a.b.c", **kwargs)
        self.assertEqual(password, run(text)["DEFAULTS"]["password"])

    def test_a_changed_layout_is_refused(self):
        """A script without the DEFAULTS or the lookup line is an error."""
        without_defaults = UPSTREAM.replace("DEFAULTS = {", "SETTINGS = {")
        with self.assertRaises(ValueError):
            self.module.dyndns_client(without_defaults, hostname="a.b.c", **KWARGS)
        without_lookup = UPSTREAM.replace("ip_lookup_url", "lookup")
        with self.assertRaises(ValueError):
            self.module.dyndns_client(without_lookup, hostname="a.b.c", **KWARGS)

    def test_one_kind_of_name_is_needed(self):
        """Either the hostname or the suffix, not both and not none."""
        with self.assertRaises(ValueError):
            self.module.dyndns_client(UPSTREAM, **KWARGS)
        with self.assertRaises(ValueError):
            self.module.dyndns_client(
                UPSTREAM, hostname="a.b.c", generic_suffix=".d", **KWARGS
            )


if __name__ == "__main__":
    unittest.main()
