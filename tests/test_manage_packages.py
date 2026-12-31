"""Packages are managed by one task with a fallback to nobest."""

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"


def load(name):
    """The tasks of a file of tasks/."""
    return yaml.safe_load((TASKS / name).read_text(encoding="utf-8"))


def walk(tasks):
    """Every task, with the tasks of blocks, rescues and always sections."""
    for task in tasks:
        yield task
        for key in ("block", "rescue", "always"):
            yield from walk(task.get(key, []))


class ManagePackagesTest(unittest.TestCase):
    """The shared task and its callers."""

    def test_the_second_try_uses_dnf_with_nobest(self):
        """The first try is the package module, the rescue is dnf with nobest."""
        task = load("manage_packages.yml")[0]
        first = task["block"][0]
        retry = task["rescue"][0]
        self.assertIn("ansible.builtin.package", first)
        self.assertEqual(retry["ansible.builtin.dnf"]["nobest"], True)
        self.assertEqual(first["register"], retry["register"])

    def test_the_downgrades_are_remembered_and_shown(self):
        """The rescue notifies the handler that prints the list."""
        task = load("manage_packages.yml")[0]
        remember = task["rescue"][1]
        self.assertEqual(remember["notify"], "Show the downgraded packages")
        handlers = yaml.safe_load((ROOT / "handlers/main.yml").read_text())
        names = [handler["name"] for handler in handlers]
        self.assertEqual(names[-1], "Show the downgraded packages")

    def test_the_package_tasks_import_the_shared_task(self):
        """No task of packages.yml installs from a requirements file itself."""
        text = (TASKS / "packages.yml").read_text(encoding="utf-8")
        for title in (
            "the EL repositories",
            "the Remi repository",
            "the Raven repository",
            "the packages of the role",
            "the PHP 7.4 packages",
            "the UEK packages",
        ):
            self.assertIn(f"manage_packages_title: {title}", text)
        for task in walk(load("packages.yml")):
            for module in ("ansible.builtin.package", "ansible.builtin.dnf"):
                self.assertNotIn(module, task, task["name"])

    def test_the_repository_packages_skip_the_key_check(self):
        """Remi and Raven install their release RPM before the key exists."""
        text = (TASKS / "packages.yml").read_text(encoding="utf-8")
        self.assertEqual(text.count("manage_packages_disable_gpg_check: true"), 2)
        shared = (TASKS / "manage_packages.yml").read_text(encoding="utf-8")
        self.assertEqual(shared.count("disable_gpg_check:"), 2)

    def test_the_rest_of_the_php74_restart_reads_the_shared_result(self):
        """The restart of php74-php-fpm reads manage_packages_result."""
        text = (TASKS / "packages.yml").read_text(encoding="utf-8")
        self.assertNotIn("php74_packages", text)
        self.assertRegex(text, re.compile(r"manage_packages_result\.changed"))

    def test_the_image_layer_has_what_the_package_tasks_import(self):
        """The image build copies only some files: the shared task and the
        handlers are among them, or import_tasks looks in the folder of the
        playbook."""
        text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        for source in ("tasks/manage_packages.yml", "handlers/main.yml"):
            self.assertRegex(
                text,
                rf"(?m)^COPY {source} /tmp/roles/ansible_mailserver/{source}$",
            )

    def test_the_requirements_file_names_the_sieve_compiler(self):
        """The quick test and the role take sievec from the same list."""
        lines = (ROOT / "files/dnf/base.txt").read_text().splitlines()
        self.assertIn("dovecot-pigeonhole", lines)
        script = (ROOT / "tests/spamassassin-lint.sh").read_text()
        self.assertIn("files/dnf/base.txt", script)


if __name__ == "__main__":
    unittest.main()
