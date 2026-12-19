"""Tests of the FTP passive ports: the nftables rules, their unit and the handlers.

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks" / "ftp.yml"
HANDLERS = ROOT / "handlers" / "main.yml"
NFT = ROOT / "templates" / "nftables" / "ftp_passive.nft.j2"
UNIT = ROOT / "templates" / "systemd" / "ftp-passive-firewall.service.j2"


def read(path):
    """The text of a file."""
    return path.read_text(encoding="utf-8")


def unit_option(unit_text, option):
    """The words of every line that starts with option=, for example After=."""
    words = []
    for match in re.finditer(rf"^{option}=(.*)$", unit_text, flags=re.MULTILINE):
        words.extend(match.group(1).split())
    return words


def handler_names():
    """The names of the handlers in the order of handlers/main.yml."""
    return re.findall(r"^- name: (.*)$", read(HANDLERS), flags=re.MULTILINE)


class FtpPassivePortsTest(unittest.TestCase):
    """Checks of the rules of the passive ports and of the unit that loads them."""

    def test_only_vsftpd_receives_on_the_passive_ports(self):
        """The rules accept the passive ports for vsftpd only, then drop them."""
        rules = read(NFT)
        accept = 'socket cgroupv2 level {{ ftp_cgroup_level }} "{{ ftp_cgroup_path }}"'
        self.assertIn(accept, rules)
        self.assertLess(rules.index(accept), rules.index("counter drop"))
        self.assertEqual(2, rules.count("{{ ftp_passive_min_port }}-"))
        unit = read(UNIT)
        self.assertIn("nft -f /etc/nftables/ftp_passive.nft", unit)
        self.assertIn("nft delete table inet ftp_passive", unit)
        self.assertNotIn("flush ruleset", rules + unit)

    def test_the_rules_follow_vsftpd(self):
        """The rules load after vsftpd, with it, and are removed with it.

        nft looks up the cgroup of vsftpd.service when it loads the rules, so
        the unit must not be ordered before vsftpd or required by it.
        """
        unit = read(UNIT)
        self.assertIn("vsftpd.service", unit_option(unit, "After"))
        self.assertIn("vsftpd.service", unit_option(unit, "PartOf"))
        self.assertIn("vsftpd.service", unit_option(unit, "WantedBy"))
        self.assertNotIn("vsftpd.service", unit_option(unit, "Before"))
        self.assertNotIn("vsftpd.service", unit_option(unit, "RequiredBy"))
        self.assertNotIn("firewalld.service", unit_option(unit, "Requires"))

    def test_the_rules_restart_after_vsftpd(self):
        """The handler of the rules comes after the handler of vsftpd."""
        names = handler_names()
        self.assertLess(
            names.index("Restart vsftpd"),
            names.index("Restart ftp-passive-firewall"),
        )

    def test_the_rules_are_not_validated_with_nft(self):
        """The file is not checked with nft -c: the cgroup of vsftpd may not exist."""
        tasks = read(TASKS)
        self.assertIn("nftables/ftp_passive.nft.j2", tasks)
        self.assertNotIn("validate:", tasks)

    def test_the_nftables_tasks_need_a_known_cgroup(self):
        """The three tasks run only where the depth of the cgroup is known."""
        tasks = read(TASKS)
        self.assertIn("src: /proc/1/cgroup", tasks)
        self.assertEqual(3, tasks.count("when: ftp_cgroup_known | bool"))
        self.assertIn("notify: Restart ftp-passive-firewall", tasks)


if __name__ == "__main__":
    unittest.main()
