"""Tests of templates/wireguard/nat-routing.sh.j2, rendered and run with stubs."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import jinja2

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "wireguard" / "nat-routing.sh.j2"
VARS = {
    "ansible_facts": {"default_ipv4": {"alias": "eth0"}},
    "wireguard": {
        "interface": "wg0",
        "ipv4_pool": "10.8.0.0/24",
        "ipv6_pool": "fd00::/64",
        "listen_port": 51820,
    },
}
STUB = '#!/bin/bash\necho "$(basename "$0") $*" >> "${CALLS}"\n'


class NatRoutingScriptTest(unittest.TestCase):
    """One script adds or removes the rules, as its first argument says."""

    def setUp(self) -> None:
        """Render the template with the stubs of iptables and ip6tables."""
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        environment = jinja2.Environment(
            keep_trailing_newline=True,
            trim_blocks=True,
            undefined=jinja2.StrictUndefined,
        )
        text = environment.from_string(TEMPLATE.read_text(encoding="utf-8"))
        script = text.render(**VARS).replace("/sbin/", f"{self.folder}/")
        self.script = self.folder / "nat-routing.sh"
        self.script.write_text(script, encoding="utf-8")
        for name in ("iptables", "ip6tables"):
            stub = self.folder / name
            stub.write_text(STUB, encoding="utf-8")
            stub.chmod(0o755)

    def run_script(self, *arguments: str) -> tuple[int, list[str]]:
        """Run the script; return its exit code and the calls of the stubs."""
        calls = self.folder / "calls.log"
        calls.write_text("", encoding="utf-8")
        result = subprocess.run(
            ["bash", str(self.script), *arguments],
            env={**os.environ, "CALLS": str(calls)},
            capture_output=True,
            text=True,
            check=False,
        )
        return result.returncode, calls.read_text(encoding="utf-8").splitlines()

    def test_add_puts_every_rule_at_the_top(self) -> None:
        """Eleven rules, each inserted at position 1 of its chain."""
        code, calls = self.run_script("add")
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 11)
        self.assertEqual(
            calls[0],
            "iptables -t nat -I POSTROUTING 1 -s 10.8.0.0/24 -o eth0 -j MASQUERADE",
        )
        self.assertTrue(all(" -I " in call and " 1 " in call for call in calls))

    def test_remove_deletes_the_rules_that_add_inserts(self) -> None:
        """The same rules in the same order, with -D and without a position."""
        _, added = self.run_script("add")
        code, removed = self.run_script("remove")
        self.assertEqual(code, 0)
        expected = [re.sub(r" -I (\w+) 1", r" -D \1", call) for call in added]
        self.assertEqual(removed, expected)

    def test_the_udp_port_is_opened_for_ipv4_only(self) -> None:
        """The port of the tunnel has a rule for iptables and none for ip6tables."""
        _, calls = self.run_script("add")
        udp = [call for call in calls if "--dport 51820" in call]
        self.assertEqual(len(udp), 1)
        self.assertTrue(udp[0].startswith("iptables "))

    def test_each_ip_version_has_its_own_pool(self) -> None:
        """The masquerade rules name the pool of their IP version."""
        _, calls = self.run_script("add")
        self.assertIn("-s 10.8.0.0/24", "\n".join(calls[:6]))
        masquerade = [c for c in calls if c.startswith("ip6tables") and "nat" in c]
        self.assertIn("-s fd00::/64", masquerade[0])

    def test_another_argument_changes_nothing(self) -> None:
        """No argument and an unknown one end with 2 and run no firewall tool."""
        for arguments in ((), ("flush",)):
            with self.subTest(arguments=arguments):
                code, calls = self.run_script(*arguments)
                self.assertEqual(code, 2)
                self.assertEqual(calls, [])

    def test_the_server_config_calls_it_with_the_action(self) -> None:
        """PostUp adds and PostDown removes, with the same script."""
        text = (ROOT / "templates" / "wireguard" / "server.conf.j2").read_text(
            encoding="utf-8"
        )
        script = "/etc/wireguard/helper/nat-routing.sh"
        self.assertIn(f"PostUp = {script} add", text)
        self.assertIn(f"PostDown = {script} remove", text)


if __name__ == "__main__":
    unittest.main()
