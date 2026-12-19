"""Tests of the change of the DKIM selector.

A new selector must leave nothing of the old one that is in use: the TXT
records of old selectors are deleted from the local zone, the key table has
only the entries of the new selector, and the signing table points to it. The
tests render the expressions of the task files with Jinja2, with the filters
and tests that Ansible adds, and run them on sample data; nothing else runs.
PyYAML and Jinja2 are needed.
"""

import pathlib
import re
import unittest

import yaml

try:
    import jinja2
except ImportError:  # pragma: no cover
    jinja2 = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
PROPAGATE = next(TASKS.rglob("propagate_dkim_txt_records.yml"))
DKIM = next(TASKS.rglob("dkim.yml"))
DELETE = "delete_dns_record.yml"
NEW = "20261219"
OLD = "20220222"
ZONE_LINE = '{}._domainkey.example.test\t3600\tIN\tTXT\t"v=DKIM1; p=A"'


def walk(tasks, parents=()):
    """Yield (task, blocks around it) for every task of a list."""
    for task in tasks or []:
        yield task, parents
        for key in ("block", "rescue", "always"):
            yield from walk(task.get(key), parents + (task,))


def load(path):
    """The (task, parents) pairs of a file."""
    return list(walk(yaml.safe_load(path.read_text(encoding="utf-8"))))


def render(text, **variables):
    """Render a template string with the filters and tests of Ansible."""
    env = jinja2.Environment()
    env.filters["regex_escape"] = lambda s: re.escape(str(s))
    env.filters["regex_replace"] = lambda s, p, r: re.sub(p, r, s)
    env.tests["search"] = lambda s, p: re.search(p, s) is not None
    env.tests["match"] = lambda s, p: re.match(p, s) is not None
    return env.from_string(text).render(**variables)


def old_selectors(zone):
    """The list that the task of the role makes from the lines of a zone."""
    task = next(
        t
        for t, _ in load(PROPAGATE)
        if "old_dkim_selectors" in t.get("ansible.builtin.set_fact", {})
    )
    template = task["ansible.builtin.set_fact"]["old_dkim_selectors"]
    result = render(
        template,
        dkim_zone={"stdout_lines": zone},
        domain_item="example.test",
        dkim_selector=int(NEW),
    )
    return eval(result)  # pylint: disable=eval-used  # a list of strings


@unittest.skipIf(jinja2 is None, "Jinja2 is not installed")
class DkimSelectorTest(unittest.TestCase):
    """Old selectors leave the zone and the key table; the new one signs."""

    def test_the_zone_lines_give_the_old_selectors(self):
        """Only TXT records of old selectors of the domain are found."""
        zone = [
            ZONE_LINE.format(OLD),
            ZONE_LINE.format(NEW),
            ZONE_LINE.format("20200101").replace("test\t", "test.\t"),
            '_dmarc.example.test\t3600\tIN\tTXT\t"v=DMARC1; p=none"',
            ZONE_LINE.format(OLD).replace("example", "other"),
            "example.test\t3600\tIN\tMX\t10 mail.example.test",
        ]
        self.assertEqual([OLD, "20200101"], old_selectors(zone))

    def test_the_new_selector_alone_leaves_nothing_to_delete(self):
        """A zone that has only the new selector gives an empty list."""
        self.assertEqual([], old_selectors([ZONE_LINE.format(NEW)]))

    def test_the_old_records_are_deleted_only_in_the_local_zone(self):
        """The deletion loops over the list and needs public_dns."""
        delete, parents = next(
            (t, p)
            for t, p in load(PROPAGATE)
            if DELETE in str(t.get("ansible.builtin.include_tasks", ""))
        )
        self.assertIn("old_dkim_selectors", delete["loop"])
        self.assertEqual("TXT", delete["vars"]["record"]["type"])
        conditions = [str(t.get("when", "")) for t in (delete,) + parents]
        self.assertTrue(any("public_dns" in c for c in conditions))

    def test_the_key_table_loses_old_selectors(self):
        """Entries of other selectors go, the entry of the new one stays."""
        task = next(
            t
            for t, _ in load(DKIM)
            if t.get("ansible.builtin.lineinfile", {}).get("state") == "absent"
            and "KeyTable" in t["ansible.builtin.lineinfile"]["path"]
        )
        template = task["ansible.builtin.lineinfile"]["regexp"]
        regexp = render(template, dkim_selector=int(NEW), item="example.test")
        old = f"{OLD}._domainkey.example.test example.test:{OLD}:/k/{OLD}.private"
        new = f"{NEW}._domainkey.example.test example.test:{NEW}:/k/{NEW}.private"
        other = f"{OLD}._domainkey.other.test other.test:{OLD}:/k/{OLD}.private"
        self.assertIsNotNone(re.search(regexp, old))
        self.assertIsNone(re.search(regexp, new))
        self.assertIsNone(re.search(regexp, other))

    def test_signing_uses_the_new_selector(self):
        """Selector, key table and signing table are set from dkim_selector."""
        text = DKIM.read_text(encoding="utf-8")
        self.assertIn('key: "Selector", value: "{{ dkim_selector }}"', text)
        self.assertIn("{{ dkim_selector }}._domainkey.{{ item }}", text)


if __name__ == "__main__":
    unittest.main()
