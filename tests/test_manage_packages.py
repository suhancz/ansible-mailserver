"""The shared package task: the nobest fallback and the option for the key."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TASK = ROOT / "tasks/os/manage_packages.yml"
OPTION = "manage_packages_disable_gpg_check"


class ManagePackagesTest(unittest.TestCase):
    """tasks/os/manage_packages.yml and the tasks that import it."""

    def test_both_tries_take_the_option_and_only_the_second_has_nobest(self):
        """The package module and the nobest retry pass disable_gpg_check."""
        block = yaml.safe_load(TASK.read_text(encoding="utf-8"))[0]
        first = block["block"][0]["ansible.builtin.package"]
        retry = block["rescue"][0]["ansible.builtin.dnf"]
        for call in (first, retry):
            self.assertIn(OPTION, call["disable_gpg_check"])
            self.assertIn("default(omit)", call["disable_gpg_check"])
        self.assertNotIn("nobest", first)
        self.assertTrue(retry["nobest"])

    def test_the_option_is_not_used_where_the_key_is_imported_first(self):
        """The key of Remi and of Kolab is imported, so the check stays on."""
        for path in (ROOT / "tasks").rglob("*.yml"):
            if path != TASK:
                text = path.read_text(encoding="utf-8")
                self.assertNotIn(f"{OPTION}:", text, path.name)
        text = (ROOT / "tasks/os/packages.yml").read_text(encoding="utf-8")
        for key in ("Accept Remi GPG key", "Accept Kolab GPG key"):
            self.assertIn(key, text)


if __name__ == "__main__":
    unittest.main()
