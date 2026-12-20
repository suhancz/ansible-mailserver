"""Tests of the size of the DH parameters.

The role generates /etc/letsencrypt/dh.pem with the variable dhparam_size and
4096 bits as the default, so a server gets the strong size. The tests of the
deployment (container and ACME jobs) set 2048: 4096 bits took more than 19
minutes of one CPU on the runner and ended the ACME job at its time limit.

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Every variable file that deploys the role in a test
TEST_VARIABLE_FILES = ("tests/extra_vars.yml", "tests/upgrade/old_vars.yml")


def load(relative):
    """The YAML of a file of the repository."""
    path = ROOT / relative
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class DhparamSizeTest(unittest.TestCase):
    """The default of the role and the size of the tests."""

    def test_the_task_uses_the_variable_with_a_default_of_4096(self):
        """A server without the variable gets 4096 bits."""
        tasks = load("tasks/security/ssl.yml")
        found = [
            task
            for task in tasks
            if task.get("name") == "Generate OpenSSL DHParam"
        ]
        self.assertEqual(len(found), 1)
        size = found[0]["community.crypto.openssl_dhparam"]["size"]
        self.assertEqual(size, "{{ dhparam_size | default(4096) }}")

    def test_the_role_does_not_set_a_smaller_size(self):
        """The defaults do not define dhparam_size: only a test lowers it."""
        self.assertNotIn("dhparam_size", load("defaults/main.yml"))

    def test_every_deployment_test_uses_2048(self):
        """The deployment tests generate the smaller parameters."""
        for relative in TEST_VARIABLE_FILES:
            with self.subTest(file=relative):
                self.assertEqual(load(relative)["dhparam_size"], 2048)


if __name__ == "__main__":
    unittest.main()
