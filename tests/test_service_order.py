"""Tests of the order of the services.

The tests pin what exists now; a new service is a decision about its place, so
it is added here too.

- the handler of the rules of the FTP passive ports comes after the handler of
  vsftpd (handlers run in the order of the file, not of the notifications);
- the unit of the FTP passive ports declares what it waits for: the rules need
  the cgroup of the running vsftpd, so the unit is After= and PartOf= vsftpd.

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(relative):
    """The YAML of a file of the repository."""
    path = ROOT / relative
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def text(relative):
    """The text of a file of the repository."""
    return (ROOT / relative).read_text(encoding="utf-8")


def unit_option(unit_text, option):
    """The words of every line that starts with option=, for example After=."""
    words = []
    for match in re.finditer(rf"^{option}=(.*)$", unit_text, flags=re.MULTILINE):
        words.extend(match.group(1).split())
    return words


def handler_names():
    """The names of the handlers in the order of handlers/main.yml."""
    return [handler["name"] for handler in load("handlers/main.yml")]


class HandlerOrderTest(unittest.TestCase):
    """The order of the restart handlers."""

    def test_the_ftp_rules_come_after_vsftpd(self):
        """nft needs the cgroup of the running vsftpd for the passive ports."""
        names = handler_names()
        self.assertLess(
            names.index("Restart vsftpd"),
            names.index("Restart ftp-passive-firewall"),
        )


class UnitDependencyTest(unittest.TestCase):
    """What the units and the drop-ins wait for."""

    def test_the_ftp_rules_follow_vsftpd(self):
        """The rules load after vsftpd, with it and are removed with it."""
        conf = text("templates/systemd/ftp-passive-firewall.service.j2")
        self.assertIn("vsftpd.service", unit_option(conf, "After"))
        self.assertIn("vsftpd.service", unit_option(conf, "PartOf"))
        self.assertIn("vsftpd.service", unit_option(conf, "WantedBy"))
        self.assertNotIn("vsftpd.service", unit_option(conf, "Before"))
        self.assertNotIn("vsftpd.service", unit_option(conf, "RequiredBy"))
        self.assertNotIn("firewalld.service", unit_option(conf, "Requires"))


if __name__ == "__main__":
    unittest.main()
