"""Tests of tasks/misc/ftp.yml: the firewall, the certificate and the logging.

The tests read the task file; nothing runs.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FTP = ROOT / "tasks" / "misc" / "ftp.yml"
PAM = ROOT / "files" / "pam" / "vsftpd-sssd"
GROUP = ROOT / "tasks" / "ldap" / "ftp_group.yml"
LDAP_MAIN = ROOT / "tasks" / "ldap" / "main.yml"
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

    def test_the_control_port_is_opened(self):
        """Explicit FTPS logs in on port 21, the passive ports come after."""
        self.assertTrue({"ftp", "21/tcp"} & set(firewall_loop()))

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

    def test_the_template_is_checked_with_nft_without_the_cgroup_line(self):
        """A syntax error stops the template task, before the file is installed.

        nft looks up the cgroup of vsftpd.service, which does not exist before
        vsftpd has started, so the check runs on a copy without that line.
        """
        tasks = text()
        match = re.search(r"^    validate: >-\n      (.*)\n", tasks, re.MULTILINE)
        self.assertIsNotNone(match)
        command = match.group(1)
        self.assertIn("nft -c -f -", command)
        self.assertIn("%s", command)
        self.assertIn('sed "/socket cgroupv2/d"', command)
        self.assertEqual(1, tasks.count("validate:"))
        task = tasks.split("nftables/ftp_passive.nft.j2")[1].split("- name:")[0]
        self.assertIn("validate:", task)

    def test_the_ci_job_checks_the_cgroup_line_with_a_real_cgroup(self):
        """The job nft-ftp-passive checks the whole rendered file."""
        script = (ROOT / "tests" / "nft_ftp_passive_container.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn('mkdir -p "/sys/fs/cgroup/${cgroup}"', script)
        self.assertIn("nft -c -f /tmp/ftp_passive.nft", script)
        self.assertIn("nonsense", script)
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("  nft-ftp-passive:\n", workflow)
        self.assertIn("--cgroupns=host", workflow.split("  nft-ftp-passive:")[1])
        self.assertIn("      - nft-ftp-passive\n", workflow)
        self.assertIn("needs.nft-ftp-passive.result == 'success'", workflow)

    def test_the_nftables_tasks_need_a_known_cgroup(self):
        """The nftables tasks run where the cgroup depth is known."""
        tasks = text()
        self.assertIn("nftables/ftp_passive.nft.j2", tasks)
        self.assertIn("src: /proc/1/cgroup", tasks)
        self.assertEqual(3, tasks.count("when: ftp_cgroup_known | bool"))
        self.assertNotIn("when: not (mailserver_container", tasks)
        self.assertIn("ftp_cgroup_base != ''", tasks)
        handlers = HANDLERS.read_text(encoding="utf-8")
        self.assertIn("- name: Restart ftp-passive-firewall", handlers)

    def test_the_certificate_comes_with_its_chain(self):
        """vsftpd gets the full chain, not the bare certificate."""
        value = setting("rsa_cert_file")
        self.assertIsNotNone(value)
        self.assertTrue(value.endswith('/fullchain.pem"'))

    def test_the_ssl_debug_log_is_off(self):
        """The SSL debug log stays off."""
        self.assertEqual('"NO"', setting("debug_ssl"))

    def test_the_role_keeps_no_list_of_ftp_users(self):
        """Who may log in is decided in LDAP, not by a file of the role."""
        self.assertEqual('"NO"', setting("userlist_enable"))
        self.assertNotIn("userlist_deny", text())
        self.assertNotIn("vsftpd.userlist", text())

    def test_only_members_of_the_ftp_group_log_in(self):
        """The PAM stack lets in members of the ftp group only."""
        lines = [
            line.split()
            for line in PAM.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for stack in ("auth", "account"):
            modules = [line[2] for line in lines if line[0] == stack]
            self.assertEqual(["pam_succeed_if.so", "pam_sss.so"], modules)
        for line in lines:
            if line[2] == "pam_succeed_if.so":
                self.assertEqual(["user", "ingroup", "ftp"], line[3:6])

    def test_the_ftp_group_is_added_to_ldap(self):
        """The ftp group is created in LDAP by the LDAP tasks."""
        group = GROUP.read_text(encoding="utf-8")
        self.assertIn("cn: ftp", group)
        self.assertIn("posixGroup", group)
        self.assertIn("ldap/ftp_group.yml", LDAP_MAIN.read_text(encoding="utf-8"))

    def test_the_users_are_made_members_of_the_ftp_group(self):
        """An existing group gets the users that are missing, nothing is removed."""
        group = GROUP.read_text(encoding="utf-8")
        self.assertIn("community.general.ldap_attrs:", group)
        self.assertIn("state: present", group)
        self.assertNotIn("state: absent", group)
        self.assertNotIn("state: exact", group)

    def test_tcp_wrappers_are_off(self):
        """The vsftpd of EL8 has no TCP wrappers and refuses tcp_wrappers=YES."""
        ftp_text = FTP.read_text(encoding="utf-8")
        self.assertIn('key: "tcp_wrappers", value: "NO"', ftp_text)
        self.assertNotIn('"tcp_wrappers", value: "YES"', ftp_text)


if __name__ == "__main__":
    unittest.main()
