"""Tests of tasks/generate_wireguard_keys.yml.

The config of a peer is built as a dict. A JSON text that is combined with a
dict fails in current ansible-core ("expected dicts but got ... a
_AnsibleTaggedStr"), which stopped the full build at the task that adds the
server to the WireGuard config array. The keys are secrets, so every task
that handles one has no_log. The tests read the file; nothing runs. PyYAML and
Jinja2 are needed.
"""

import ast
import base64
import pathlib
import sys
import unittest

import yaml

try:
    import jinja2
except ImportError:  # pragma: no cover
    jinja2 = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = next((ROOT / "tasks").rglob("generate_wireguard_keys.yml"))


def tasks():
    """The tasks of the file."""
    return yaml.safe_load(FILE.read_text(encoding="utf-8"))


def task_named(start):
    """The task whose name starts with the text."""
    return next(t for t in tasks() if t["name"].startswith(start))


def render(template, **variables):
    """Render a template that returns a dict, like Ansible does."""
    env = jinja2.Environment()
    env.filters["combine"] = lambda a, b: {**a, **b}
    text = env.from_string(template).render(**variables)
    return ast.literal_eval(text)


@unittest.skipIf(jinja2 is None, "Jinja2 is not installed")
class WireguardKeysTest(unittest.TestCase):
    """The peer config is a dict, and the secrets stay out of the logs."""

    def peer(self, name, psk=None):
        """The dict of the task for a peer."""
        template = task_named("Generate JSON config")["ansible.builtin.set_fact"][
            "wg_configs_json"
        ]
        variables = {
            "wg_name": name,
            "wg_owner": "alice",
            "wg_cidr": "10.0.0.2/32",
            "wg_privatekey_output": {"stdout": "PRIVATE"},
            "wg_publickey_output": {"stdout": "PUBLIC"},
            "wg_psk_output": {"stdout": psk or "PSK"},
        }
        return render(template, **variables)

    def test_a_client_has_a_preshared_key(self):
        """A client gets keys, owner, address and the pre-shared key."""
        self.assertEqual(
            {
                "laptop": {
                    "privatekey": "PRIVATE",
                    "publickey": "PUBLIC",
                    "owner": "alice",
                    "cidr": "10.0.0.2/32",
                    "psk": "PSK",
                }
            },
            self.peer("laptop"),
        )

    def test_the_server_has_no_preshared_key(self):
        """The server peer has no psk entry."""
        self.assertNotIn("psk", self.peer("server")["server"])

    def test_the_config_is_not_a_json_text(self):
        """The task does not build a quoted JSON text."""
        value = task_named("Generate JSON config")["ansible.builtin.set_fact"]
        self.assertNotIn('"privatekey"', str(value))

    def test_no_preshared_key_for_the_server(self):
        """wg genpsk does not run for the server."""
        conditions = task_named("Generate pre-shared key")["when"]
        self.assertIn('wg_name != "server"', conditions)

    def test_every_key_task_has_no_log(self):
        """Tasks that handle a private or pre-shared key have no_log."""
        for task in tasks():
            text = str(task)
            if any(w in text for w in ("privatekey", "wg_psk", "genkey", "genpsk")):
                self.assertTrue(task.get("no_log"), task["name"])


@unittest.skipIf(jinja2 is None, "Jinja2 is not installed")
class SavedClientKeysTest(unittest.TestCase):
    """A client keeps the keys of its saved config unless the owner sets them."""

    CONFIG = (
        "[Interface]\nAddress = 10.0.0.2/32\nPrivateKey = SAVEDPRIVATE=\n\n"
        "[Peer]\nPublicKey = SERVERPUBLIC=\nPresharedKey = SAVEDPSK=\n"
    )

    @staticmethod
    def environment():
        """A Jinja environment with the filters of Ansible and of the role."""
        sys.path.insert(0, str(ROOT / "filter_plugins"))
        try:
            # pylint: disable-next=import-outside-toplevel,import-error
            from wireguard_config import parse_wireguard_config
        finally:
            sys.path.pop(0)
        env = jinja2.Environment()
        env.filters["b64decode"] = lambda v: base64.b64decode(v).decode()
        env.filters["parse_wireguard_config"] = parse_wireguard_config
        return env

    def saved(self, name, **variables):
        """The value of a fact of the task that takes the saved keys."""
        facts = task_named("Take the saved keys")["ansible.builtin.set_fact"]
        variables = {"wg_ldap_device": {}, **variables}
        return self.environment().from_string(facts[name]).render(**variables).strip()

    def content(self):
        """The slurped saved config."""
        return {
            "wg_client_conf": {
                "content": base64.b64encode(self.CONFIG.encode()).decode()
            }
        }

    def test_the_keys_are_taken_from_the_saved_config(self):
        """The private key and the pre-shared key of the peer are read."""
        self.assertEqual(
            "SAVEDPRIVATE=", self.saved("wg_saved_privatekey", **self.content())
        )
        self.assertEqual("SAVEDPSK=", self.saved("wg_saved_psk", **self.content()))

    def test_no_saved_config_gives_empty_keys(self):
        """A client without a saved config has no saved keys."""
        self.assertEqual("", self.saved("wg_saved_privatekey", wg_client_conf={}))
        self.assertEqual("", self.saved("wg_saved_psk", wg_client_conf={}))

    def fetched(self, start, **variables):
        """The key that the fetch task gives."""
        fact = task_named(start)["ansible.builtin.set_fact"]
        text = next(iter(fact.values()))["stdout"]
        return jinja2.Environment().from_string(text).render(**variables).strip()

    def test_the_key_of_the_owner_wins(self):
        """A key in the inventory is used, not the saved one."""
        self.assertEqual(
            "OWNER",
            self.fetched(
                "Fetch private key", wg_privatekey="OWNER", wg_saved_privatekey="OLD"
            ),
        )
        self.assertEqual(
            "OWNER",
            self.fetched("Fetch pre-shared key", wg_psk="OWNER", wg_saved_psk="OLD"),
        )

    def test_the_saved_key_is_used_otherwise(self):
        """Without a key of the owner the saved one is used."""
        self.assertEqual(
            "OLD",
            self.fetched(
                "Fetch private key", wg_privatekey="", wg_saved_privatekey="OLD"
            ),
        )
        self.assertEqual(
            "OLD",
            self.fetched("Fetch pre-shared key", wg_psk="", wg_saved_psk="OLD"),
        )

    def test_new_keys_only_without_owner_and_saved_keys(self):
        """wg genkey and wg genpsk run only when neither source has a key."""
        self.assertIn(
            'wg_saved_privatekey == ""', task_named("Generate private key")["when"]
        )
        self.assertIn(
            'wg_saved_psk == ""', task_named("Generate pre-shared key")["when"]
        )

    def test_the_saved_config_is_read_for_clients_only(self):
        """The server has no client config; the secret tasks have no_log."""
        self.assertIn(
            'wg_name != "server"', task_named("Check the saved config")["when"]
        )
        self.assertIn(
            'wg_name != "server"', task_named("Read the saved config")["when"]
        )
        self.assertTrue(task_named("Read the saved config")["no_log"])
        self.assertTrue(task_named("Take the saved keys")["no_log"])


if __name__ == "__main__":
    unittest.main()
