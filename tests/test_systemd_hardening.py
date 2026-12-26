"""Tests of the sandboxing drop-ins of the services (nothing runs).

tasks/systemd/hardening.yml installs the drop-ins of Apache, vsftpd and the
directory server (SELinux is permissive for Kolab). The tests pin that every
file it names exists with the directive it is named for, that each unit has the
handler that restarts it, that Apache gets no NoNewPrivileges (it runs the PHP
code of Kolab and of the user sites) and that tasks/main.yml imports the file.
tests/systemd-hardening.sh runs the drop-ins with systemd in CI. Run: python3
-m unittest discover -s tests -v (PyYAML is needed).
"""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

DIRECTIVES = {
    "hardening-kernel.conf": [
        "ProtectKernelTunables=yes",
        "ProtectKernelModules=yes",
        "ProtectControlGroups=yes",
    ],
    "hardening-privileges.conf": ["NoNewPrivileges=yes"],
}
HANDLERS = {
    "httpd": "Restart httpd",
    "vsftpd": "Restart vsftpd",
    "dirsrv@": "Restart the directory server",
}


def load(relative):
    """The YAML of a file of the repository."""
    return yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))


def drop_ins():
    """The loop of the copy task: unit, file and handler of each drop-in."""
    for task in load("tasks/systemd/hardening.yml"):
        if "ansible.builtin.copy" in task:
            return task["loop"]
    raise AssertionError("no copy task in tasks/systemd/hardening.yml")


class SystemdHardeningTest(unittest.TestCase):
    """The drop-ins exist, say what they are named for and have handlers."""

    def test_files_have_their_directives(self):
        """Each file has a [Service] section and its directives."""
        for name, lines in DIRECTIVES.items():
            content = (ROOT / "files/systemd" / name).read_text(encoding="utf-8")
            self.assertIn("[Service]", content)
            for line in lines:
                self.assertIn(line, content.splitlines(), name)

    def test_every_item_names_an_existing_file_and_its_handler(self):
        """Every item has a known file and the handler of its unit."""
        handlers = [h["name"] for h in load("handlers/main.yml")]
        for item in drop_ins():
            self.assertIn(item["file"], DIRECTIVES)
            self.assertEqual(HANDLERS[item["unit"]], item["handler"])
            self.assertIn(item["handler"], handlers)

    def test_kernel_settings_for_all_three_units(self):
        """Apache, vsftpd and the directory server get the kernel settings."""
        units = {i["unit"] for i in drop_ins() if i["file"].endswith("kernel.conf")}
        self.assertEqual(set(HANDLERS), units)

    def test_apache_gets_no_new_privileges_never(self):
        """Only vsftpd and the directory server get NoNewPrivileges."""
        units = {i["unit"] for i in drop_ins() if i["file"].endswith("privileges.conf")}
        self.assertEqual({"vsftpd", "dirsrv@"}, units)

    def test_directories_cover_every_unit(self):
        """The first task makes the drop-in directory of every unit."""
        task = load("tasks/systemd/hardening.yml")[0]
        self.assertEqual(set(HANDLERS), set(task["loop"]))

    def test_main_imports_the_file(self):
        """tasks/main.yml imports the task file."""
        imports = [
            task.get("ansible.builtin.import_tasks") for task in load("tasks/main.yml")
        ]
        self.assertIn("systemd/hardening.yml", imports)


if __name__ == "__main__":
    unittest.main()
