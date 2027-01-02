"""Tests of the probes of port 443 from the sources of the views test.

The probe of tests/lan_source_443_container.sh (job lan-source-443 of
.github/workflows/tests.yml) and the probe of the recursor mode of
tests/container_deploy.sh use the sources of the views test. The tests read
the files and check the syntax of the scripts; nothing runs. Run: python3 -m
unittest discover -s tests -v (PyYAML is needed).
"""

import pathlib
import re
import subprocess
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROBE = ROOT / "tests/lan_source_443_container.sh"
DEPLOY = ROOT / "tests/container_deploy.sh"
WORKFLOW = ROOT / ".github/workflows/tests.yml"


def assigned(text, variable):
    """The value of a shell variable that a script sets at the start of a line."""
    return re.search(rf"^{variable}=(\S+)", text, re.MULTILINE).group(1)


class LanSource443Test(unittest.TestCase):
    """The sources, the syntax, the call in the recursor mode and the job."""

    def test_the_sources_are_those_of_the_views_test(self):
        """The probe uses the LAN and the outside source of the views test."""
        probe = PROBE.read_text(encoding="utf-8")
        deploy = DEPLOY.read_text(encoding="utf-8")
        for variable in ("lan_source", "outside_source"):
            self.assertEqual(assigned(probe, variable), assigned(deploy, variable))

    def test_the_probe_covers_port_443_and_a_control_port(self):
        """Port 443 is probed with port 53 and a free port as controls."""
        text = PROBE.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^ports=\(443 53 8443\)$")
        self.assertIn("--interface", text)
        self.assertIn("##### lan-source: FAILED", text)

    def test_the_scripts_are_valid_bash(self):
        """bash -n reads both scripts without running them."""
        for path in (PROBE, DEPLOY):
            subprocess.run(["bash", "-n", str(path)], check=True)

    def test_the_recursor_mode_probes_port_443(self):
        """check_dns_views calls the probe after the sources are on the loopback."""
        text = DEPLOY.read_text(encoding="utf-8")
        start = text.index("check_dns_views() {")
        end = text.index("check_port_443_sources() {")
        body = text[start:end]
        self.assertIn("\tcheck_port_443_sources\n", body)
        self.assertLess(
            body.index('ip addr add "${outside_source}/32" dev lo'),
            body.index("\tcheck_port_443_sources\n"),
        )

    def test_the_job_is_in_the_report(self):
        """The report job waits for the job and counts its result."""
        text = WORKFLOW.read_text(encoding="utf-8")
        jobs = yaml.safe_load(text)["jobs"]
        self.assertIn("lan-source-443", jobs)
        self.assertIn("lan-source-443", jobs["report"]["needs"])
        self.assertIn("needs.lan-source-443.result == 'success'", text)
        steps = jobs["lan-source-443"]["steps"]
        runs = " ".join(
            step.get("run", "") + (step.get("with") or {}).get("script", "")
            for step in steps
        )
        self.assertIn("tests/lan_source_443_container.sh", runs)


if __name__ == "__main__":
    unittest.main()
