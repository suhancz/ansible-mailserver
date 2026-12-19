"""Tests of the order of the services and of their fail2ban jails.

The rule of the repository (AGENTS.md): every service that the role configures
starts in the order of its dependencies, and its fail2ban jails are enabled
right after its task file. The tests pin what exists now; a new service is a
decision about its place, so it is added here too.

- the handlers of the DNS services restart pdns, the recursor and DNSDist in
  that order, and the rules of the FTP passive ports after vsftpd (handlers
  run in the order of the file, not of the notifications);
- the drop-ins of the recursor and DNSDist, the units of the certificates, the
  unit of WireGuard and the unit of the FTP passive ports declare what they
  wait for (After= with Wants=; the rules of the FTP passive ports need the
  cgroup of the running vsftpd, so they are After= and PartOf= vsftpd);
- the jails that a task file enables early are also in the list of the end of
  the role, which is the safety net for a log that does not exist yet.

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

# The jail files: the task file that includes security/fail2ban_jails.yml and
# the service (unit) that the jails belong to.
JAIL_FILES = {
    "tasks/httpd/main.yml": "httpd",
    "tasks/mail/postfix.yml": "postfix",
    "tasks/mariadb/main.yml": "mariadb",
    "tasks/misc/ftp.yml": "vsftpd",
}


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


def included_jails(relative):
    """The jails that a task file enables through fail2ban_jails.yml."""
    jails = []
    for task in load(relative):
        include = task.get("ansible.builtin.include_tasks")
        if include == "security/fail2ban_jails.yml":
            jails.extend(entry["jail"] for entry in task["vars"]["fail2ban_logs"])
    return jails


def included_units(relative):
    """The units that a task file gives to fail2ban_jails.yml."""
    return {
        task["vars"]["fail2ban_unit"]
        for task in load(relative)
        if task.get("ansible.builtin.include_tasks") == "security/fail2ban_jails.yml"
    }


def late_jails():
    """The jails that tasks/security/fail2ban.yml enables at the end."""
    jails = []
    for task in load("tasks/security/fail2ban.yml"):
        if task.get("name") == "Enable fail2ban jails":
            jails.extend(task["loop"])
    return jails


class HandlerOrderTest(unittest.TestCase):
    """The order of the restart handlers."""

    def test_the_dns_services_restart_in_the_order_of_their_dependencies(self):
        """pdns, then the recursor that forwards to it, then DNSDist."""
        names = handler_names()
        order = ["Restart pdns", "Restart pdns-recursor", "Restart dnsdist"]
        positions = [names.index(name) for name in order]
        self.assertEqual(positions, sorted(positions))

    def test_the_ftp_rules_come_after_vsftpd(self):
        """nft needs the cgroup of the running vsftpd for the passive ports."""
        names = handler_names()
        self.assertLess(
            names.index("Restart vsftpd"),
            names.index("Restart ftp-passive-firewall"),
        )


class UnitDependencyTest(unittest.TestCase):
    """What the units and the drop-ins wait for."""

    def test_the_recursor_waits_for_pdns(self):
        """The drop-in of the recursor orders and wants pdns."""
        conf = text("files/systemd/pdns-recursor-after-pdns.conf")
        self.assertIn("pdns.service", unit_option(conf, "After"))
        self.assertIn("pdns.service", unit_option(conf, "Wants"))

    def test_dnsdist_waits_for_both_backends(self):
        """The drop-in of DNSDist orders and wants pdns and the recursor."""
        conf = text("files/systemd/dnsdist-after-dns.conf")
        for unit in ("pdns.service", "pdns-recursor.service"):
            with self.subTest(unit=unit):
                self.assertIn(unit, unit_option(conf, "After"))
                self.assertIn(unit, unit_option(conf, "Wants"))

    def test_the_dropins_are_installed(self):
        """The task file copies both drop-ins, and only with public_dns."""
        dropins = text("tasks/dns/dropins.yml")
        for name in (
            "pdns-recursor-after-pdns.conf",
            "dnsdist-after-dns.conf",
        ):
            with self.subTest(file=name):
                self.assertIn(name, dropins)
        main = text("tasks/dns/main.yml")
        self.assertRegex(
            main,
            r"import_tasks: dns/dropins\.yml\n\s+when: public_dns \| bool",
        )

    def test_the_certificate_units_wait_for_the_dns_services(self):
        """lego asks DNSDist, the recursor and pdns: all three are wanted."""
        units = (
            "files/systemd/certificate-issue.service",
            "templates/systemd/certificate-renewal.service.j2",
        )
        for relative in units:
            conf = text(relative)
            for unit in (
                "pdns.service",
                "pdns-recursor.service",
                "dnsdist.service",
            ):
                with self.subTest(file=relative, unit=unit):
                    self.assertIn(unit, unit_option(conf, "After"))
                    self.assertIn(unit, unit_option(conf, "Wants"))

    def test_the_ftp_rules_follow_vsftpd(self):
        """The rules load after vsftpd, with it and are removed with it."""
        conf = text("templates/systemd/ftp-passive-firewall.service.j2")
        self.assertIn("vsftpd.service", unit_option(conf, "After"))
        self.assertIn("vsftpd.service", unit_option(conf, "PartOf"))
        self.assertIn("vsftpd.service", unit_option(conf, "WantedBy"))
        self.assertNotIn("vsftpd.service", unit_option(conf, "Before"))
        self.assertNotIn("vsftpd.service", unit_option(conf, "RequiredBy"))
        self.assertNotIn("firewalld.service", unit_option(conf, "Requires"))

    def test_wireguard_waits_for_the_network_firewall_and_postfix(self):
        """The restart of the tunnel and its mail come after those units."""
        conf = text("templates/systemd/wg_vpn.service.j2")
        after = unit_option(conf, "After")
        for unit in (
            "network-online.target",
            "firewalld.service",
            "postfix.service",
        ):
            with self.subTest(unit=unit):
                self.assertIn(unit, after)


class Fail2banJailTest(unittest.TestCase):
    """The jails of the services and the order of fail2ban."""

    def test_every_jail_file_names_its_service(self):
        """The task file gives the jails the unit of its service."""
        for relative, unit in JAIL_FILES.items():
            with self.subTest(file=relative):
                self.assertEqual(included_units(relative), {unit})

    def test_only_a_finished_service_is_started_early(self):
        """Only vsftpd is started by its jail task: nothing else is complete."""
        started = []
        for relative in JAIL_FILES:
            for task in load(relative):
                include = task.get("ansible.builtin.include_tasks")
                if include != "security/fail2ban_jails.yml":
                    continue
                if task["vars"].get("fail2ban_start"):
                    started.append(task["vars"]["fail2ban_unit"])
        self.assertEqual(started, ["vsftpd"])

    def test_an_early_jail_is_also_in_the_list_of_the_end(self):
        """A log that did not exist yet is picked up at the end of the role."""
        late = set(late_jails())
        for relative in JAIL_FILES:
            for jail in included_jails(relative):
                with self.subTest(file=relative, jail=jail):
                    self.assertIn(jail, late)

    def test_the_ssh_jails_are_early_and_not_late(self):
        """fail2ban_early.yml enables SSH; the end of the role does not."""
        early = text("tasks/security/fail2ban_early.yml")
        for jail in ("sshd", "selinux-ssh"):
            with self.subTest(jail=jail):
                self.assertIn(f"- {jail}", early)
                self.assertNotIn(jail, late_jails())

    def test_the_jail_task_checks_for_a_log(self):
        """A jail without a log would stop fail2ban: it is skipped."""
        jails = text("tasks/security/fail2ban_jails.yml")
        self.assertIn("ansible.builtin.find", jails)
        self.assertIn("item.matched | default(0) > 0", jails)


if __name__ == "__main__":
    unittest.main()
