"""The sieve lint of SpamAssassin uses the compiler of Dovecot, not Cyrus."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/spamassassin-lint.yml"
SCRIPT = ROOT / "tests/spamassassin-lint.sh"
SIEVE = "files/spamassassin/SpamToJunk.sieve"


class SpamassassinLintTest(unittest.TestCase):
    """The job and the script behind it."""

    def test_the_job_runs_the_sieve_mode_in_the_image(self):
        """The sieve job runs tests/spamassassin-lint.sh sieve in the :2 image."""
        document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        run = "\n".join(
            step.get("run", "") for step in document["jobs"]["sieve"]["steps"]
        )
        self.assertIn("ghcr.io/suhancz/ansible-mailserver:2", run)
        self.assertIn("spamassassin-lint.sh sieve", run)
        self.assertEqual(document["jobs"]["report"]["needs"], ["sieve"])

    def test_the_compiler_is_the_one_of_dovecot(self):
        """dovecot-pigeonhole is installed and Cyrus is not named."""
        for path in (SCRIPT, WORKFLOW):
            text = path.read_text(encoding="utf-8").lower()
            self.assertNotIn("cyrus", text, path.name)
        self.assertIn("dovecot-pigeonhole", SCRIPT.read_text(encoding="utf-8"))

    def test_the_script_checks_the_script_of_the_role_and_a_broken_one(self):
        """The role's file must compile and a broken file must be refused."""
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn(f'check "sievec {SIEVE}"', text)
        self.assertIn('control "a broken sieve script"', text)
        self.assertTrue((ROOT / SIEVE).is_file())

    def test_the_script_prints_what_it_does(self):
        """Every step is announced and the report excerpt keeps those lines."""
        text = SCRIPT.read_text(encoding="utf-8")
        for announced in (
            "install ${packages[*]} with dnf",
            "compile files/spamassassin/SpamToJunk.sieve",
            "control: a broken script must be refused",
            "done: every check passed",
        ):
            self.assertIn(announced, text)
        self.assertEqual(text.count('echo "##### run: $*"'), 2)
        document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        collect = next(
            step
            for step in document["jobs"]["sieve"]["steps"]
            if str(step.get("uses", "")).endswith("collect-log")
        )
        for pattern in (
            "##### step",
            "##### installed",
            "##### run",
            "##### heartbeat",
        ):
            self.assertIn(pattern, collect["with"]["patterns"])

    def test_the_package_install_prints_a_heartbeat(self):
        """dnf prints no progress into a pipe, so a ticker shows it is alive."""
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("heartbeat() {", text)
        self.assertIn("heartbeat dnf -y install --refresh", text)

    def test_the_role_compiles_it_with_the_same_compiler(self):
        """The task of the role runs sievec on the file that the job lints."""
        task = (ROOT / "tasks/spamassassin.yml").read_text(encoding="utf-8")
        self.assertIn("sievec /var/mail/SpamToJunk.sieve", task)


if __name__ == "__main__":
    unittest.main()
