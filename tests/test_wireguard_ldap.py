"""Tests of the WireGuard devices in LDAP (tasks/wireguard/ldap_*.yml).

LDAP is the source of truth of the WireGuard keys. The tests read the files of
the role and render single expressions; nothing runs, so the ACIs and the
schema are not tried on a directory server. They check that:

- the schema has the attributes and the object class that the tasks use, with
  OIDs of the one arc of the role, and the key attributes have no matching
  rule (a filter cannot match a key);
- the ACIs name both key attributes, allow the owner by userattr and USERDN
  (no selfdn) and deny everybody else;
- every LDAP task that handles a key has no_log, and all connect over LDAPS;
- the order of the keys is: inventory, LDAP, config file, new key;
- the order of the tasks is: subtree, read, server key, save.
"""

# pylint: disable=duplicate-code
# The Jinja environment of the key tests is the same in test_wireguard_keys
import base64
import pathlib
import re
import sys
import unittest

import yaml

try:
    import jinja2
except ImportError:  # pragma: no cover
    jinja2 = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks" / "wireguard"
ARC = "2.25.192436310437227309310598919406333357324"
KEYS = ("wgPrivateKey", "wgPresharedKey")


def text(path):
    """The text of a file of the role."""
    return (ROOT / path).read_text(encoding="utf-8")


def tasks(name):
    """The tasks of a file of tasks/wireguard."""
    return yaml.safe_load((TASKS / name).read_text(encoding="utf-8"))


def schema_lines(kind):
    """The attributeTypes or objectClasses lines of the schema file."""
    lines = text("files/ldap/62wireguard.ldif").splitlines()
    return [line for line in lines if line.startswith(kind + ":")]


def attribute_names():
    """The names of the attributes that the schema defines."""
    return {
        re.search(r"NAME '(\w+)'", line).group(1)
        for line in schema_lines("attributeTypes")
    }


class SchemaTest(unittest.TestCase):
    """The schema file of the WireGuard devices."""

    def test_every_oid_is_in_the_arc_of_the_role(self):
        """All OIDs start with the UUID arc, and none is used twice."""
        oids = [
            re.search(r"\( ([\d.]+) NAME", line).group(1)
            for line in schema_lines("attributeTypes") + schema_lines("objectClasses")
        ]
        self.assertEqual(6, len(oids))
        self.assertEqual(len(oids), len(set(oids)))
        for oid in oids:
            self.assertTrue(oid.startswith(ARC + "."), oid)

    def test_the_keys_cannot_be_searched(self):
        """The key attributes have no matching rule and hold one value."""
        for line in schema_lines("attributeTypes"):
            name = re.search(r"NAME '(\w+)'", line).group(1)
            if name in KEYS:
                with self.subTest(name=name):
                    for rule in ("EQUALITY", "ORDERING", "SUBSTR"):
                        self.assertNotIn(rule, line)
                    self.assertIn("SINGLE-VALUE", line)

    def test_the_owner_is_a_dn(self):
        """userattr with USERDN compares DNs, so wgOwner has the DN syntax."""
        line = next(
            line for line in schema_lines("attributeTypes") if "'wgOwner'" in line
        )
        self.assertIn("1.3.6.1.4.1.1466.115.121.1.12", line)
        self.assertIn("distinguishedNameMatch", line)

    def test_the_object_class_uses_defined_attributes(self):
        """The object class names only attributes that exist."""
        line = schema_lines("objectClasses")[0]
        names = set(re.findall(r"\b(wg\w+)\b", line)) - {"wgDevice"}
        self.assertEqual(set(), names - attribute_names())
        self.assertIn("wgPrivateKey", line.split("MAY")[0])
        self.assertIn("wgPresharedKey", line.split("MAY")[1])

    def test_the_tasks_use_defined_attributes(self):
        """Every wg attribute of the LDAP tasks is in the schema."""
        for name in ("ldap_read.yml", "ldap_save.yml", "ldap_setup.yml"):
            used = set(re.findall(r"\bwg[A-Z]\w+", (TASKS / name).read_text()))
            with self.subTest(file=name):
                self.assertEqual(set(), used - attribute_names() - {"wgDevice"})

    def test_the_schema_file_is_installed(self):
        """The schema task copies the file and replaces it when it changes."""
        loop = tasks("../ldap/schema.yml")[0]["loop"]
        self.assertIn({"name": "62wireguard.ldif", "force": True}, loop)


class AciTest(unittest.TestCase):
    """The ACIs of ou=wireguard."""

    @staticmethod
    def acis():
        """The ACI texts with the folding of YAML applied."""
        block = tasks("ldap_setup.yml")[1]
        return [" ".join(aci.split()) for aci in block["vars"]["wg_ldap_acis"]]

    def test_three_acis(self):
        """Find, read keys, deny."""
        self.assertEqual(3, len(self.acis()))

    def test_every_aci_names_a_complete_bind_rule(self):
        """Each is one target, a version block, and ends with a semicolon."""
        for aci in self.acis():
            with self.subTest(aci=aci):
                self.assertRegex(aci, r'^\(targetattr = "[^"]+"\)\(version 3\.0; ')
                self.assertTrue(aci.endswith(";)"))

    def test_the_owner_may_read_the_keys_over_tls(self):
        """The allow rule for the keys reads only, by userattr, with ssf."""
        aci = next(a for a in self.acis() if "read the keys" in a)
        self.assertIn("allow (read)", aci)
        self.assertIn('userattr = "wgOwner#USERDN"', aci)
        self.assertIn('ssf >= "128"', aci)
        for key in KEYS:
            self.assertIn(key, aci)

    def test_everybody_else_is_denied(self):
        """The deny rule names both keys, excludes the admin and the owner."""
        aci = next(
            a for a in self.acis() if a.split("; ")[1].startswith('acl "WireGuard keys')
        )
        self.assertIn("deny (all)", aci)
        for key in KEYS:
            self.assertIn(key, aci)
        self.assertIn('userdn != "ldap:///{{ wg_ldap_admin_dn }}"', aci)
        self.assertIn('userattr != "wgOwner#USERDN"', aci)

    def test_no_selfdn_and_no_search_of_the_keys(self):
        """No selfdn rule, and the find rule does not name a key."""
        for aci in self.acis():
            self.assertNotIn("selfdn", aci.lower())
        find = next(a for a in self.acis() if "find their devices" in a)
        for key in KEYS:
            self.assertNotIn(key, find)


class TaskFilesTest(unittest.TestCase):
    """No logs of keys, LDAPS only, the order of the tasks."""

    def test_the_tasks_that_handle_keys_have_no_log(self):
        """The search, the fact and the block that saves have no_log."""
        for task in tasks("ldap_read.yml"):
            with self.subTest(task=task["name"]):
                self.assertTrue(task.get("no_log"))
        self.assertTrue(tasks("ldap_save.yml")[0].get("no_log"))

    def test_every_connection_uses_ldaps(self):
        """All the LDAP modules connect to an ldaps:// URL."""
        for name in ("ldap_read.yml", "ldap_save.yml", "ldap_setup.yml"):
            body = (TASKS / name).read_text()
            with self.subTest(file=name):
                self.assertIn('server_uri: "ldaps://{{ mailserver_domain }}/"', body)
                self.assertNotRegex(body, "ldap:" + "//(?!/)")

    def test_a_failed_search_is_no_empty_inventory(self):
        """The search task has no ignore_errors and no failed_when override."""
        search = tasks("ldap_read.yml")[0]
        self.assertNotIn("ignore_errors", search)
        self.assertNotIn("failed_when", search)

    def test_the_order_in_main(self):
        """Subtree, read, LDAP key of the server, owner settings, then the keys."""
        body = (TASKS / "main.yml").read_text()
        order = [
            "wireguard/ldap_setup.yml",
            "wireguard/ldap_read.yml",
            "name: Let the private key of the server in LDAP win",
            "name: Set WireGuard server config",
            "name: Generate WireGuard server keys",
            "name: Generate WireGuard client keys",
        ]
        positions = [body.index(part) for part in order]
        self.assertEqual(sorted(positions), positions)

    def test_every_device_is_saved_after_its_keys(self):
        """The last task of the key file saves the device in LDAP."""
        last = tasks("generate_wireguard_keys.yml")[-1]
        self.assertEqual(
            "wireguard/ldap_save.yml", last["ansible.builtin.include_tasks"]
        )

    def test_the_server_is_owned_by_the_admin_and_has_no_psk(self):
        """The owner DN of the server is the admin; only clients get a psk."""
        body = (TASKS / "ldap_save.yml").read_text()
        self.assertIn("wg_ldap_admin_dn if wg_name == 'server'", body)
        self.assertIn("combine({} if wg_name == 'server' else", body)


class DevicesFilterTest(unittest.TestCase):
    """The filter that turns a search result into devices."""

    @staticmethod
    def devices(results):
        """Run the filter of the role."""
        sys.path.insert(0, str(ROOT / "filter_plugins"))
        try:
            # pylint: disable-next=import-outside-toplevel,import-error
            from wireguard_config import wireguard_devices
        finally:
            sys.path.pop(0)
        return wireguard_devices(results)

    def test_a_client_and_the_server(self):
        """Strings and one-item lists give the same device."""
        result = self.devices(
            [
                {
                    "cn": "laptop",
                    "wgOwner": ["uid=alice,ou=people,dc=x"],
                    "wgPrivateKey": "PRIV",
                    "wgPublicKey": "PUB",
                    "wgPresharedKey": "PSK",
                    "wgAddress": "10.0.0.2, fd00::2",
                },
                {"cn": "server", "wgPrivateKey": "SPRIV"},
            ]
        )
        self.assertEqual(
            {
                "owner": "uid=alice,ou=people,dc=x",
                "privatekey": "PRIV",
                "publickey": "PUB",
                "psk": "PSK",
                "cidr": "10.0.0.2, fd00::2",
            },
            result["laptop"],
        )
        self.assertEqual("SPRIV", result["server"]["privatekey"])
        self.assertEqual("", result["server"]["psk"])

    def test_nothing_found_is_an_empty_dict(self):
        """An empty subtree gives no devices; an entry without a name is skipped."""
        self.assertEqual({}, self.devices([]))
        self.assertEqual({}, self.devices(None))
        self.assertEqual({}, self.devices([{"wgPrivateKey": "X"}]))


@unittest.skipIf(jinja2 is None, "Jinja2 is not installed")
class KeyOrderTest(unittest.TestCase):
    """Inventory, then LDAP, then the config file, then a new key."""

    CONFIG = (
        "[Interface]\nPrivateKey = FILEPRIVATE=\n\n[Peer]\nPresharedKey = FILEPSK=\n"
    )

    def saved(self, name, ldap, with_file=True):
        """The saved key of the task, with an LDAP device and perhaps a file."""
        sys.path.insert(0, str(ROOT / "filter_plugins"))
        try:
            # pylint: disable-next=import-outside-toplevel,import-error
            from wireguard_config import parse_wireguard_config
        finally:
            sys.path.pop(0)
        env = jinja2.Environment()
        env.filters["b64decode"] = lambda v: base64.b64decode(v).decode()
        env.filters["parse_wireguard_config"] = parse_wireguard_config
        task = next(
            t
            for t in tasks("generate_wireguard_keys.yml")
            if t["name"].startswith("Take the saved keys")
        )
        content = base64.b64encode(self.CONFIG.encode()).decode() if with_file else ""
        variables = {"wg_ldap_device": ldap, "wg_client_conf": {"content": content}}
        template = task["ansible.builtin.set_fact"][name]
        return env.from_string(template).render(**variables).strip()

    def test_ldap_wins_over_the_file(self):
        """A device in LDAP keeps its keys, whatever the file says."""
        ldap = {"privatekey": "LDAPPRIVATE=", "psk": "LDAPPSK="}
        self.assertEqual("LDAPPRIVATE=", self.saved("wg_saved_privatekey", ldap))
        self.assertEqual("LDAPPSK=", self.saved("wg_saved_psk", ldap))

    def test_the_file_is_used_when_ldap_has_no_device(self):
        """The first run takes the keys of the file; the save moves them."""
        self.assertEqual("FILEPRIVATE=", self.saved("wg_saved_privatekey", {}))
        self.assertEqual("FILEPSK=", self.saved("wg_saved_psk", {}))

    def test_neither_gives_an_empty_key(self):
        """Then the next tasks make a new key."""
        self.assertEqual("", self.saved("wg_saved_privatekey", {}, with_file=False))
        self.assertEqual("", self.saved("wg_saved_psk", {}, with_file=False))

    def test_the_inventory_still_wins(self):
        """The fetch task uses the key of the owner before the saved one."""
        fact = next(
            t
            for t in tasks("generate_wireguard_keys.yml")
            if t["name"].startswith("Fetch private key")
        )
        template = fact["ansible.builtin.set_fact"]["wg_privatekey_output"]["stdout"]
        value = (
            jinja2.Environment()
            .from_string(template)
            .render(wg_privatekey="OWNER", wg_saved_privatekey="LDAP")
        )
        self.assertEqual("OWNER", value.strip())


if __name__ == "__main__":
    unittest.main()
