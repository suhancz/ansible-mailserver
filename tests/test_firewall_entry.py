"""Tests of the firewall entry that tasks/security/firewall.yml writes in a container.

A container cannot use ansible.posix.firewalld, so the task adds the port or
the service to the zone file with community.general.xml. The variables of the
task build the xpath that looks for the entry and the XML that adds it. The
tests render these variables with sample ports; nothing runs. PyYAML and
Jinja2 are needed. The kolab branch has no test of this task.
"""

import pathlib
import re
import unittest

import jinja2
import jinja2.nativetypes
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "tasks" / "security" / "firewall.yml"
NAME = "Open the firewall of the container for"


def container_task():
    """The task that writes the zone file."""
    tasks = yaml.safe_load(FILE.read_text(encoding="utf-8"))
    found = [task for task in tasks if str(task.get("name", "")).startswith(NAME)]
    assert len(found) == 1, "the container task is not there once"
    return found[0]


def render(port):
    """The variables of the container task for one port or service name."""
    env = jinja2.nativetypes.NativeEnvironment(undefined=jinja2.StrictUndefined)
    env.tests["match"] = lambda value, pattern: re.match(pattern, value) is not None
    env.filters["bool"] = lambda value: str(value).lower() in ("true", "yes", "1")
    context = {"mailserver_firewall_port": port}
    for key, expression in container_task()["vars"].items():
        context[key] = env.from_string(expression).render(**context)
    return context


class FirewallEntryTest(unittest.TestCase):
    """A port gets a port entry and a name gets a service entry."""

    def test_a_port_with_its_protocol_gets_a_port_entry(self):
        """1234/tcp is a port of the protocol tcp."""
        context = render("1234/tcp")
        self.assertEqual(
            "/zone/port[@port='1234'][@protocol='tcp']",
            context["firewall_entry_xpath"],
        )
        self.assertEqual(
            '<port port="1234" protocol="tcp"/>', context["firewall_entry_xml"]
        )

    def test_a_port_range_stays_one_entry(self):
        """5000-5100/udp is one port entry with the range."""
        context = render("5000-5100/udp")
        self.assertEqual(
            "/zone/port[@port='5000-5100'][@protocol='udp']",
            context["firewall_entry_xpath"],
        )
        self.assertEqual(
            '<port port="5000-5100" protocol="udp"/>', context["firewall_entry_xml"]
        )

    def test_a_name_gets_a_service_entry(self):
        """https is a firewalld service."""
        context = render("https")
        self.assertEqual(
            "/zone/service[@name='https']", context["firewall_entry_xpath"]
        )
        self.assertEqual('<service name="https"/>', context["firewall_entry_xml"])

    def test_a_service_name_with_a_dash_stays_a_service(self):
        """smtp-submission is a service, not a range."""
        context = render("smtp-submission")
        self.assertEqual(
            "/zone/service[@name='smtp-submission']", context["firewall_entry_xpath"]
        )

    def test_a_number_without_a_protocol_is_no_port(self):
        """A port needs its protocol; 25 alone is taken as a name."""
        context = render("25")
        self.assertEqual("/zone/service[@name='25']", context["firewall_entry_xpath"])

    def test_the_task_runs_only_in_a_container(self):
        """The zone file is written only when mailserver_container is true."""
        self.assertIn("mailserver_container", str(container_task()["when"]))
        self.assertIn("bool", str(container_task()["when"]))


if __name__ == "__main__":
    unittest.main()
