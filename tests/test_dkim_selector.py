"""Tests of the change of the DKIM selector.

A new selector must leave nothing of the old one that is in use: the TXT
records of old selectors are deleted from the local zone with the PowerDNS
API, the key table has only the entries of the new selector, and the signing
table points to it. The tests render the expressions of the task files with
Jinja2, with the filters and tests that Ansible adds, and run them on sample
data; nothing else runs. PyYAML and Jinja2 are needed.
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
NEW = "20261219"
OLD = "20220222"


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
    env.filters["community.general.dict_kv"] = lambda v, k: {k: v}
    env.filters["combine"] = lambda a, b: {**a, **b}
    env.tests["search"] = lambda s, p: re.search(p, s) is not None
    env.tests["match"] = lambda s, p: re.match(p, s) is not None
    return env.from_string(text).render(**variables)


def rrset(name, kind="TXT"):
    """One record set of the answer of the PowerDNS API."""
    return {"name": name, "type": kind, "records": []}


def uri_tasks(method):
    """The tasks of the file that call the API with a method."""
    return [
        (t, p)
        for t, p in load(PROPAGATE)
        if t.get("ansible.builtin.uri", {}).get("method", "GET") == method
    ]


def old_names(rrsets):
    """The list that the task of the role makes from the zone of the API."""
    task = next(
        t
        for t, _ in load(PROPAGATE)
        if "old_dkim_names" in t.get("ansible.builtin.set_fact", {})
    )
    template = task["ansible.builtin.set_fact"]["old_dkim_names"]
    result = render(
        template,
        dkim_zone={"json": {"rrsets": rrsets}},
        domain_item="example.test",
        dkim_selector=int(NEW),
    )
    return eval(result)  # pylint: disable=eval-used  # a list of strings


@unittest.skipIf(jinja2 is None, "Jinja2 is not installed")
class DkimSelectorTest(unittest.TestCase):
    """Old selectors leave the zone and the key table; the new one signs."""

    def test_the_zone_gives_the_old_dkim_names(self):
        """Only TXT records of old selectors of the domain are found."""
        rrsets = [
            rrset(f"{OLD}._domainkey.example.test."),
            rrset(f"{NEW}._domainkey.example.test."),
            rrset("20200101._domainkey.example.test."),
            rrset("_dmarc.example.test."),
            rrset(f"{OLD}._domainkey.other.test."),
            rrset(f"{OLD}._domainkey.example.test.", "A"),
            rrset("example.test.", "MX"),
        ]
        self.assertEqual(
            [f"{OLD}._domainkey.example.test.", "20200101._domainkey.example.test."],
            old_names(rrsets),
        )

    def test_the_new_selector_alone_leaves_nothing_to_delete(self):
        """A zone that has only the new selector gives an empty list."""
        self.assertEqual([], old_names([rrset(f"{NEW}._domainkey.example.test.")]))

    def test_the_deletion_uses_the_api_and_needs_public_dns(self):
        """One PATCH deletes the record sets, in the local zone only."""
        patches = uri_tasks("PATCH")
        self.assertEqual(1, len(patches))
        task, parents = patches[0]
        module = task["ansible.builtin.uri"]
        self.assertEqual(204, module["status_code"])
        self.assertIn("/zones/", module["url"])
        self.assertIn("X-API-Key", module["headers"])
        conditions = [str(t.get("when", "")) for t in (task,) + parents]
        self.assertTrue(any("public_dns" in c for c in conditions))
        self.assertIn("old_dkim_names", task["when"])

    def test_the_patch_body_deletes_txt_record_sets(self):
        """The rrsets of the body are named, TXT and a DELETE change."""
        task, _ = uri_tasks("PATCH")[0]
        template = task["ansible.builtin.uri"]["body"]["rrsets"]
        names = [f"{OLD}._domainkey.example.test.", "20200101._domainkey.example.test."]
        rendered = render(template, old_dkim_names=names)
        result = eval(rendered)  # pylint: disable=eval-used
        self.assertEqual(
            [{"name": n, "type": "TXT", "changetype": "DELETE"} for n in names],
            result,
        )

    def test_the_zone_is_rectified_after_a_deletion(self):
        """The API call for the rectification runs only after a deletion."""
        puts = uri_tasks("PUT")
        self.assertEqual(1, len(puts))
        task, _ = puts[0]
        url = task["ansible.builtin.uri"]["url"].rstrip()
        self.assertTrue(url.endswith("/rectify"))
        self.assertIn("old_dkim_names", task["when"])

    def test_no_pdnsutil_in_the_cleanup(self):
        """The cleanup does not call pdnsutil."""
        text = PROPAGATE.read_text(encoding="utf-8")
        self.assertNotIn("pdnsutil", text)
        self.assertNotIn("delete_dns_record", text)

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
