"""The SpamAssassin lint job: what it runs and that it prints its progress."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/spamassassin-lint.yml"
SCRIPT = ROOT / "tests/spamassassin-lint.sh"
SIEVE = "files/spamassassin/SpamToJunk.sieve"
MODES = ("rules", "sieve")


def jobs():
    """Return the jobs of the workflow."""
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


class SpamassassinLintTest(unittest.TestCase):
    """The jobs and the script behind them."""

    def test_every_mode_has_a_job_in_the_image(self):
        """Each job runs tests/spamassassin-lint.sh MODE in the :2 image."""
        for mode in MODES:
            run = "\n".join(step.get("run", "") for step in jobs()[mode]["steps"])
            self.assertIn("ghcr.io/suhancz/ansible-mailserver:2", run, mode)
            self.assertIn(f"spamassassin-lint.sh {mode}", run, mode)
        self.assertEqual(sorted(jobs()["report"]["needs"]), sorted(MODES))

    def test_the_script_checks_the_script_of_the_role_and_a_broken_one(self):
        """The role's file must compile and a broken file must be refused."""
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn(f'check "sievec {SIEVE}"', text)
        self.assertIn('control "a broken sieve script"', text)
        self.assertTrue((ROOT / SIEVE).is_file())

    def test_the_script_prints_what_it_does(self):
        """Every step is announced and the report excerpts keep those lines."""
        text = SCRIPT.read_text(encoding="utf-8")
        for announced in (
            "install ${packages[*]} with dnf",
            "lint the rules that tests/spamassassin_rules.yml writes",
            "compile files/spamassassin/SpamToJunk.sieve",
            "control: a broken script must be refused",
            "done: every check passed",
        ):
            self.assertIn(announced, text)
        self.assertEqual(text.count('echo "##### run: $*"'), 2)
        for mode in MODES:
            collect = next(
                step
                for step in jobs()[mode]["steps"]
                if str(step.get("uses", "")).endswith("collect-log")
            )
            for pattern in (
                "##### step",
                "##### installed",
                "##### run",
                "##### heartbeat",
            ):
                self.assertIn(pattern, collect["with"]["patterns"], mode)

    def test_the_package_install_prints_a_heartbeat(self):
        """dnf prints no progress into a pipe, so a ticker shows it is alive."""
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("heartbeat() {", text)
        self.assertIn("heartbeat dnf -y install --refresh", text)

    def test_the_role_compiles_it_with_the_same_compiler(self):
        """The task of the role runs sievec on the file that the job lints."""
        task = (ROOT / "tasks/mail/spamassassin.yml").read_text(encoding="utf-8")
        self.assertIn("sievec /var/mail/SpamToJunk.sieve", task)


if __name__ == "__main__":
    unittest.main()
