"""Tests of tasks/generate_wireguard_keys.yml.

The config of a peer is built as a dict. A JSON text that is combined with a
dict fails in current ansible-core ("expected dicts but got ... a
_AnsibleTaggedStr"), which stopped the full build at the task that adds the
server to the WireGuard config array. The keys are secrets, so every task
that handles one has no_log. The tests read the file; nothing runs. PyYAML and
Jinja2 are needed.
"""

import pathlib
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
    return eval(text)  # pylint: disable=eval-used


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


if __name__ == "__main__":
    unittest.main()
