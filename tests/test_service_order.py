"""Tests of the order of the services.

The tests pin what exists now; a new service is a decision about its place, so
it is added here too.

- the handler of the rules of the FTP passive ports comes after the handler of
  vsftpd (handlers run in the order of the file, not of the notifications);
- the unit of the FTP passive ports declares what it waits for: the rules need
  the cgroup of the running vsftpd, so the unit is After= and PartOf= vsftpd;
- the DNS services start in order, pdns, then the recursor, then DNSDist: the
  two drop-ins say so with After= and Wants= (not Requires=, so that a restart
  of a backend does not restart the service in front of it), tasks/dropins.yml
  installs them as order.conf, and tasks/dns.yml imports it with public_dns
  before the first DNS service is started.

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
        tasks = load("tasks/dns.yml")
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

    def test_the_ftp_rules_follow_vsftpd(self):
        """The rules load after vsftpd, with it and are removed with it."""
        conf = text("templates/systemd/ftp-passive-firewall.service.j2")
        self.assertIn("vsftpd.service", unit_option(conf, "After"))
        self.assertIn("vsftpd.service", unit_option(conf, "PartOf"))
        self.assertIn("vsftpd.service", unit_option(conf, "WantedBy"))
        self.assertNotIn("vsftpd.service", unit_option(conf, "Before"))
        self.assertNotIn("vsftpd.service", unit_option(conf, "RequiredBy"))
        self.assertNotIn("firewalld.service", unit_option(conf, "Requires"))


class DnsOrderTest(unittest.TestCase):
    """pdns first, then the recursor, then DNSDist."""

    HARD = ("Requires", "BindsTo", "PartOf", "Requisite")

    def assert_follows(self, relative, units):
        """The drop-in orders after units and wants them, nothing harder."""
        conf = text(relative)
        for unit in units:
            self.assertIn(unit, unit_option(conf, "After"), relative)
            self.assertIn(unit, unit_option(conf, "Wants"), relative)
            for option in self.HARD:
                self.assertNotIn(unit, unit_option(conf, option), relative)

    def test_the_recursor_starts_after_pdns(self):
        """The recursor forwards the zones of the mail domain to pdns."""
        self.assert_follows(
            "files/systemd/pdns-recursor-after-pdns.conf", ["pdns.service"]
        )

    def test_dnsdist_starts_after_both_backends(self):
        """The first health check of DNSDist must find pdns and the recursor."""
        self.assert_follows(
            "files/systemd/dnsdist-after-dns.conf",
            ["pdns.service", "pdns-recursor.service"],
        )

    def test_the_dropins_are_installed_for_the_right_units(self):
        """Each drop-in goes to the .service.d directory of its own unit."""
        tasks = {task["name"]: task for task in load("tasks/dropins.yml")}
        directories = tasks["Create the drop-in directories of the DNS services"]
        self.assertEqual(directories["loop"], ["pdns-recursor", "dnsdist"])
        copy = tasks["Make the DNS services start in order"]
        self.assertEqual(
            {item["unit"]: item["src"] for item in copy["loop"]},
            {
                "pdns-recursor": "pdns-recursor-after-pdns.conf",
                "dnsdist": "dnsdist-after-dns.conf",
            },
        )
        dest = copy["ansible.builtin.copy"]["dest"]
        self.assertTrue(dest.endswith(".service.d/order.conf"), dest)

    def test_the_dropins_are_in_place_before_pdns_starts(self):
        """public_dns installs them before any DNS service is started."""
        tasks = load("tasks/dns.yml")
        imports = [
            index
            for index, task in enumerate(tasks)
            if task.get("ansible.builtin.import_tasks") == "dropins.yml"
        ]
        self.assertEqual(len(imports), 1)
        self.assertEqual(tasks[imports[0]]["when"], "public_dns | bool")
        started = [
            index
            for index, task in enumerate(tasks)
            if task.get("ansible.builtin.systemd_service", {}).get("state") == "started"
        ]
        self.assertTrue(started)
        self.assertLess(imports[0], min(started))


class MariadbOrderTest(unittest.TestCase):
    """MariaDB first, then the services that read it."""

    HARD = ("Requires", "BindsTo", "PartOf", "Requisite")
    UNITS = ["pdns", "postfix", "dovecot"]

    def tasks(self):
        """The tasks of tasks/mariadb_dropins.yml by name."""
        return {task["name"]: task for task in load("tasks/mariadb_dropins.yml")}

    def test_the_dropin_waits_for_mariadb_and_wants_it(self):
        """After= and Wants=, not Requires=: a MariaDB restart is not theirs."""
        copy = self.tasks()["Make the services that use MariaDB start after it"]
        conf = copy["ansible.builtin.copy"]["content"]
        self.assertIn("mariadb.service", unit_option(conf, "After"))
        self.assertIn("mariadb.service", unit_option(conf, "Wants"))
        for option in self.HARD:
            self.assertNotIn("mariadb.service", unit_option(conf, option))

    def test_the_dropin_is_installed_for_the_right_units(self):
        """pdns (gmysql), postfix (mysql maps) and dovecot (SQL auth)."""
        tasks = self.tasks()
        directories = tasks[
            "Create the drop-in directories of the services that use MariaDB"
        ]
        self.assertEqual(directories["loop"], self.UNITS)
        copy = tasks["Make the services that use MariaDB start after it"]
        self.assertEqual(copy["loop"], self.UNITS)
        dest = copy["ansible.builtin.copy"]["dest"]
        self.assertTrue(dest.endswith(".service.d/after-mariadb.conf"), dest)

    def test_systemd_reads_the_dropins_before_the_services_start(self):
        """The daemon_reload comes after the copy, in the same file."""
        names = [task["name"] for task in load("tasks/mariadb_dropins.yml")]
        self.assertEqual(names[-1], "Read the new drop-ins")
        reload_task = load("tasks/mariadb_dropins.yml")[-1]
        self.assertTrue(reload_task["ansible.builtin.systemd_service"]["daemon_reload"])

    def test_the_dropins_come_right_after_mariadb_and_before_dns(self):
        """No service of the list is started before the drop-ins exist."""
        imports = [
            task.get("ansible.builtin.import_tasks") for task in load("tasks/main.yml")
        ]
        self.assertEqual(
            imports.index("mariadb_dropins.yml"), imports.index("mariadb.yml") + 1
        )
        self.assertLess(imports.index("mariadb_dropins.yml"), imports.index("dns.yml"))
        self.assertLess(
            imports.index("mariadb_dropins.yml"), imports.index("postfix.yml")
        )
        self.assertLess(
            imports.index("mariadb_dropins.yml"), imports.index("dovecot.yml")
        )


if __name__ == "__main__":
    unittest.main()
