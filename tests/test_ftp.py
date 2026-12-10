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


def text():
    return FTP.read_text(encoding="utf-8")


def firewall_loop():
    """The items that the firewall task of the file opens."""
    match = re.search(r"^  loop:\n((?:    - .*\n)+)", text(), re.MULTILINE)
    return [line.strip()[2:] for line in match.group(1).splitlines()]


def setting(key):
    """The value of one vsftpd setting of the file, with its quotes."""
    pattern = r'key:\s*"%s"[,\s]+value:\s*("[^"]*")' % re.escape(key)
    match = re.search(pattern, text())
    return match.group(1) if match else None


class FtpTest(unittest.TestCase):
    def test_the_control_port_is_opened(self):
        """Explicit FTPS logs in on port 21, the passive ports come after."""
        self.assertTrue({"ftp", "21/tcp"} & set(firewall_loop()))

    def test_the_passive_ports_are_opened(self):
        self.assertIn("40000-50000/tcp", firewall_loop())
        self.assertEqual('"40000"', setting("pasv_min_port"))
        self.assertEqual('"50000"', setting("pasv_max_port"))

    def test_the_certificate_comes_with_its_chain(self):
        value = setting("rsa_cert_file")
        self.assertIsNotNone(value)
        self.assertTrue(value.endswith('/fullchain.pem"'))

    def test_the_ssl_debug_log_is_off(self):
        self.assertEqual('"NO"', setting("debug_ssl"))

    def test_the_role_keeps_no_list_of_ftp_users(self):
        """Who may log in is decided in LDAP, not by a file of the role."""
        self.assertEqual('"NO"', setting("userlist_enable"))
        self.assertNotIn("userlist_deny", text())
        self.assertNotIn("vsftpd.userlist", text())

    def test_only_members_of_the_ftp_group_log_in(self):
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
        group = GROUP.read_text(encoding="utf-8")
        self.assertIn("cn: ftp", group)
        self.assertIn("posixGroup", group)
        self.assertIn("ldap/ftp_group.yml", LDAP_MAIN.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
