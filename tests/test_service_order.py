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
    "tasks/httpd/main.yml": {"httpd"},
    "tasks/mail/postfix.yml": {"postfix"},
    "tasks/mariadb/main.yml": {"mariadb"},
    "tasks/misc/ftp.yml": {"vsftpd"},
    "tasks/kolab/main.yml": {"cyrus-imapd", "sssd"},
    "tasks/misc/mongodb.yml": {"mongod"},
}

# The jails that each task file enables early, with the log that the jail
# reads (a jail is enabled only when this log exists, because fail2ban does
# not start without it).
JAIL_LOGS = {
    "tasks/kolab/main.yml": {
        "cyrus-imap": ("/var/log", "maillog"),
        "sieve": ("/var/log", "maillog"),
        "pam-generic": ("/var/log", "secure"),
    },
    "tasks/misc/mongodb.yml": {
        "mongodb-auth": ("/var/log/mongodb", "mongod.log"),
    },
}

ROUNDCUBE_LOG = "/var/log/roundcubemail/errors.log"
# The packages of MongoDB write mongod.log; the jail of fail2ban reads
# mongodb.log unless the role sets the path.
MONGODB_LOG = "/var/log/mongodb/mongod.log"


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

    def test_the_dns_services_restart_in_the_order_of_the_chain(self):
        """pdns, then the recursor that forwards to it, then DNSDist.

        Handlers run in the order of the file, not of the notifications.
        """
        names = handler_names()
        self.assertLess(
            names.index("Restart pdns"), names.index("Restart pdns-recursor")
        )
        self.assertLess(
            names.index("Restart pdns-recursor"), names.index("Restart dnsdist")
        )

    def test_every_dns_restart_is_followed_by_a_wait(self):
        """The next service of the chain finds the previous one listening."""
        handlers = load("handlers/main.yml")
        listening = {
            listen: handler
            for handler in handlers
            for listen in (
                [handler["listen"]]
                if isinstance(handler.get("listen"), str)
                else handler.get("listen", [])
            )
        }
        for restart in ("Restart pdns", "Restart pdns-recursor", "Restart dnsdist"):
            with self.subTest(restart=restart):
                self.assertIn(restart, listening)
        chain = [
            handler
            for handler in handlers
            if "answering" in handler["name"]
            and "Restart dnsdist" in handler.get("listen", [])
        ]
        self.assertEqual(len(chain), 1)
        self.assertEqual(chain[0]["when"], "public_dns | bool")

    def test_the_restarts_happen_before_the_dns_services_are_started(self):
        """A handler that ran after the start would restart a started service."""
        tasks = load("tasks/dns/main.yml")
        flush = [
            index
            for index, task in enumerate(tasks)
            if task.get("ansible.builtin.meta") == "flush_handlers"
        ]
        started = [
            index
            for index, task in enumerate(tasks)
            if task.get("ansible.builtin.systemd_service", {}).get("state") == "started"
        ]
        self.assertTrue(flush)
        self.assertLess(flush[0], min(started))


class UnitDependencyTest(unittest.TestCase):
    """What the units and the drop-ins wait for."""

    def test_the_recursor_waits_for_pdns(self):
        """The drop-in of the recursor orders and wants pdns."""
        conf = text("files/systemd/pdns-recursor-after-pdns.conf")
        self.assertIn("pdns.service", unit_option(conf, "After"))
        self.assertIn("pdns.service", unit_option(conf, "Wants"))

    def test_pdns_waits_for_mariadb(self):
        """The drop-in of pdns orders and wants MariaDB, installed before DNS."""
        dropins = text("tasks/mariadb/dropins.yml")
        self.assertIn("pdns.service.d/after-mariadb.conf", dropins)
        self.assertIn("After=mariadb.service", dropins)
        self.assertIn("Wants=mariadb.service", dropins)
        main = text("tasks/main.yml")
        order = ["mariadb/main.yml", "mariadb/dropins.yml", "dns/main.yml"]
        positions = [main.index(name) for name in order]
        self.assertEqual(positions, sorted(positions))

    def test_the_apache_jails_read_all_error_logs(self):
        """*error_log misses webdav_error.log and the like; *error*log finds them."""
        httpd = text("tasks/httpd/main.yml")
        self.assertNotIn('"*error_log"', httpd)
        self.assertIn('"*error*log"', httpd)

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
        units = ("templates/systemd/certificate-renewal.service.j2",)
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
        for relative, units in JAIL_FILES.items():
            with self.subTest(file=relative):
                self.assertEqual(included_units(relative), units)

    def test_the_jails_read_the_logs_that_they_wait_for(self):
        """Cyrus IMAP, Sieve, PAM and MongoDB: the log of each jail."""
        for relative, jails in JAIL_LOGS.items():
            found = {}
            for task in load(relative):
                include = task.get("ansible.builtin.include_tasks")
                if include != "security/fail2ban_jails.yml":
                    continue
                for entry in task["vars"]["fail2ban_logs"]:
                    found[entry["jail"]] = (entry["dir"], entry["pattern"])
            with self.subTest(file=relative):
                self.assertEqual(found, jails)

    def test_the_new_early_jails_are_in_the_list_of_the_end(self):
        """Cyrus IMAP, Sieve, PAM and MongoDB are also enabled at the end."""
        late = set(late_jails())
        for relative, jails in JAIL_LOGS.items():
            for jail in jails:
                with self.subTest(file=relative, jail=jail):
                    self.assertIn(jail, late)

    def test_the_cyrus_and_pam_jails_follow_the_services(self):
        """The jails come after the tasks that start SSSD and the Kolab services."""
        names = [task.get("name") for task in load("tasks/kolab/main.yml")]
        jails = names.index("Enable the fail2ban jails of Cyrus IMAP and Sieve")
        pam = names.index("Enable the fail2ban jail of PAM")
        self.assertLess(names.index("Enable SSSD with mkhomedir"), jails)
        self.assertLess(names.index("Enable and start the Kolab services"), jails)
        self.assertLess(jails, pam)

    def test_the_roundcube_jail_is_early_with_its_log_made_first(self):
        """The log is made before the jail, with the path of the jail."""
        for relative in ("tasks/kolab/main.yml", "tasks/security/fail2ban.yml"):
            tasks = load(relative)
            names = [task.get("name") for task in tasks]
            with self.subTest(file=relative):
                made = names.index("Make sure the Roundcube error log exists")
                jail = names.index("Enable the Roundcube login jail")
                self.assertLess(made, jail)
                touched = tasks[made]["ansible.builtin.file"]["path"]
                self.assertEqual(touched, ROUNDCUBE_LOG)
                options = {
                    item["option"]: item["value"] for item in tasks[jail]["loop"]
                }
                self.assertEqual(options["logpath"], ROUNDCUBE_LOG)
                self.assertEqual(options["enabled"], "true")

    def test_the_mongodb_jail_reads_the_log_that_mongod_writes(self):
        """The path is set before the jail is enabled, early and at the end."""
        for relative in ("tasks/misc/mongodb.yml", "tasks/security/fail2ban.yml"):
            tasks = load(relative)
            names = [task.get("name") for task in tasks]
            with self.subTest(file=relative):
                path = names.index("Set the log and the filter of the MongoDB jail")
                task = tasks[path]["community.general.ini_file"]
                self.assertEqual(task["section"], "mongodb-auth")
                options = {
                    item["option"]: item["value"] for item in tasks[path]["loop"]
                }
                self.assertEqual(options["logpath"], MONGODB_LOG)
                self.assertEqual(options["filter"], "mongodb-auth-json")
                copy = names.index("Create the fail2ban filter of MongoDB")
                self.assertLess(copy, path)
                source = tasks[copy]["ansible.builtin.copy"]["src"]
                self.assertEqual(source, "fail2ban/mongodb-auth-json.conf")
                enable = [
                    index
                    for index, item in enumerate(tasks)
                    if item.get("name")
                    in (
                        "Enable the fail2ban jail of MongoDB",
                        "Enable fail2ban jails",
                    )
                ]
                self.assertEqual(len(enable), 1)
                self.assertLess(path, enable[0])

    def test_the_new_jail_tasks_start_no_service(self):
        """None of the new jail tasks starts its service."""
        for relative in JAIL_LOGS:
            for task in load(relative):
                include = task.get("ansible.builtin.include_tasks")
                if include == "security/fail2ban_jails.yml":
                    with self.subTest(file=relative, task=task["name"]):
                        self.assertFalse(task["vars"]["fail2ban_start"])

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
