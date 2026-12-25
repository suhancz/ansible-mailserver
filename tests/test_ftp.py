"""Tests of tasks/ftp.yml: the firewall and the passive ports.

The tests read the task file; nothing runs.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FTP = ROOT / "tasks" / "ftp.yml"
DEFAULTS = ROOT / "defaults" / "main.yml"
HANDLERS = ROOT / "handlers" / "main.yml"
NFT = ROOT / "templates" / "nftables" / "ftp_passive.nft.j2"
UNIT = ROOT / "templates" / "systemd" / "ftp-passive-firewall.service.j2"


def text():
    """The content of the FTP task file."""
    return FTP.read_text(encoding="utf-8")


def firewall_loop():
    """The items that the firewall task of the file opens."""
    match = re.search(r"^  loop:\n((?:    - .*\n)+)", text(), re.MULTILINE)
    return [line.strip()[2:] for line in match.group(1).splitlines()]


def setting(key):
    """The value of one vsftpd setting of the file, with its quotes."""
    pattern = rf'key:\s*"{re.escape(key)}"[,\s]+value:\s*("[^"]*")'
    match = re.search(pattern, text())
    return match.group(1) if match else None


class FtpTest(unittest.TestCase):
    """Checks of the FTP task file and the files that go with it."""

    def test_the_passive_ports_come_from_one_place(self):
        """vsftpd, firewalld and nftables use the same range of defaults."""
        self.assertIn(
            '"{{ ftp_passive_min_port }}-{{ ftp_passive_max_port }}/tcp"',
            firewall_loop(),
        )
        self.assertEqual('"{{ ftp_passive_min_port }}"', setting("pasv_min_port"))
        self.assertEqual('"{{ ftp_passive_max_port }}"', setting("pasv_max_port"))
        defaults = DEFAULTS.read_text(encoding="utf-8")
        self.assertIn("\nftp_passive_min_port: 40000\n", defaults)
        self.assertIn("\nftp_passive_max_port: 50000\n", defaults)

    def test_only_vsftpd_receives_on_the_passive_ports(self):
        """The nftables rules accept the passive ports for vsftpd only."""
        rules = NFT.read_text(encoding="utf-8")
        accept = 'socket cgroupv2 level {{ ftp_cgroup_level }} "{{ ftp_cgroup_path }}"'
        self.assertIn(accept, rules)
        self.assertLess(rules.index(accept), rules.index("counter drop"))
        self.assertEqual(2, rules.count("{{ ftp_passive_min_port }}-"))
        unit = UNIT.read_text(encoding="utf-8")
        self.assertIn("nft -f /etc/nftables/ftp_passive.nft", unit)
        self.assertIn("nft delete table inet ftp_passive", unit)
        self.assertNotIn("flush ruleset", rules + unit)

    def test_the_drop_rule_matches_new_connections_only(self):
        """Replies to connections of the server itself are not dropped.

        A reply comes back to an ephemeral port of the client, and the range of
        the passive ports lies inside the ephemeral range of Linux (32768 to
        60999). Without ct state new the SYN-ACK of an outgoing connection (dnf,
        curl, a DoH request of the server to itself) was dropped when the
        client port fell in the range, as the connection of the views test of
        the full build did.
        """
        rules = NFT.read_text(encoding="utf-8")
        drops = [line.strip() for line in rules.splitlines() if "counter drop" in line]
        self.assertEqual(1, len(drops))
        self.assertTrue(drops[0].startswith("ct state new tcp dport "), drops[0])
        self.assertNotIn("ct state new", rules.split("counter accept")[0])

    def test_the_nftables_tasks_need_a_known_cgroup_and_do_not_validate(self):
        """The nftables tasks run where the cgroup depth is known.

        The file is not checked with nft -c: nft looks up the cgroup of
        vsftpd.service, which does not exist before vsftpd has started.
        """
        tasks = text()
        self.assertIn("nftables/ftp_passive.nft.j2", tasks)
        self.assertNotIn("validate:", tasks)
        self.assertIn("src: /proc/1/cgroup", tasks)
        self.assertEqual(3, tasks.count("when: ftp_cgroup_known | bool"))
        self.assertNotIn("when: not (mailserver_container", tasks)
        self.assertIn("ftp_cgroup_base != ''", tasks)
        handlers = HANDLERS.read_text(encoding="utf-8")
        self.assertIn("- name: Restart ftp-passive-firewall", handlers)


if __name__ == "__main__":
    unittest.main()
