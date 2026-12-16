"""Tests of tests/print_failures.sh, the digest of the failures of a log.

The script reads a log on the standard input and prints the failure lines
with their context under a title. The lines are changed, so that
tests/ci_log_to_json.py does not count the copies as events again.

Run: python3 -m unittest discover -s tests -v (bash and grep are needed).
"""

import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tests" / "print_failures.sh"

ANSIBLE_LOG = (
    """\
TASK [role : Enable the module] ***
fatal: [localhost]: FAILED! => {"msg": "first try"}
TASK [role : Reset the module] ***
ok: [localhost]
"""
    + "ok: [localhost]\n" * 30
    + """\
PLAY RECAP ***
localhost : ok=5 changed=1 unreachable=0 failed=0 skipped=0 rescued=1
"""
)


def digest(text, title="failures", context="2"):
    """Run the script on the text and return the completed process."""
    return subprocess.run(
        ["bash", str(SCRIPT), title, context],
        input=text,
        capture_output=True,
        text=True,
        check=False,
    )


class PrintFailuresTest(unittest.TestCase):
    """The title, the matches with their context, the changed prefixes."""

    def test_a_recovered_task_is_printed_with_its_context(self):
        """The fatal line and the TASK line before it are in the output."""
        result = digest(ANSIBLE_LOG)
        self.assertEqual(result.returncode, 0)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "=== failures ===")
        self.assertIn("TASK-BEFORE [role : Enable the module] ***", lines)
        self.assertTrue(any("FATAL-RESULT [localhost]" in x for x in lines))

    def test_the_context_is_limited(self):
        """Only the lines near the match are printed, not the whole log."""
        result = digest(ANSIBLE_LOG, context="1")
        self.assertNotIn("PLAY RECAP", result.stdout)
        self.assertNotIn("rescued=1", result.stdout)

    def test_the_events_of_the_parser_do_not_match_the_copies(self):
        """No printed line has the text that tests/ci_log_to_json.py counts."""
        log = ANSIBLE_LOG + "##### stage: FAILED check\n[ERROR]: Task failed\n"
        result = digest(log, context="1")
        for text in ("fatal: [", "TASK [", "##### ", "ERROR"):
            self.assertNotIn(text, result.stdout)

    def test_a_log_without_failures_gives_only_the_title(self):
        """Nothing matches: the title, no error."""
        result = digest("ok: [localhost]\nall fine\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "=== failures ===\n")

    def test_other_failures_are_found(self):
        """Python tracebacks and systemd units that failed are matches."""
        log = (
            "Traceback (most recent call last):\n"
            "systemd[1]: Failed to start Postfix.\n"
        )
        result = digest(log, context="0")
        self.assertIn("Traceback (most recent call last):", result.stdout)
        self.assertIn("Failed to start Postfix.", result.stdout)

    def test_the_digest_is_masked_like_the_rest_of_the_log(self):
        """The workflows mask result/full.log, digest included, before upload."""
        log = (
            "TASK [role : Set the password] ***\n"
            'fatal: [localhost]: FAILED! => {"password": "hunter2", '
            '"url": "https://admin:s3cret@example.test/x", '
            '"mail": "alice@example.test"}\n'
            "Authorization: Bearer abc.def.ghi\n"
        )
        printed = digest(log, context="2").stdout
        self.assertIn("hunter2", printed)
        masked = subprocess.run(
            ["bash", str(ROOT / "tests" / "mask_log.sh")],
            input=printed,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for secret in ("hunter2", "s3cret", "alice@example.test", "abc.def.ghi"):
            self.assertNotIn(secret, masked)
        self.assertIn("FATAL-RESULT", masked)

    def test_a_missing_title_is_an_error(self):
        """The script needs a title."""
        result = subprocess.run(
            ["bash", str(SCRIPT)],
            input="",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)


class WorkflowsUseTheDigestTest(unittest.TestCase):
    """A workflow that publishes a journal also prints its failures.

    The rule is in AGENTS.md: a journal is cut to its last lines, and a failure
    that was recovered is further back. A new test workflow that adds a journal
    to result/full.log has to call tests/print_failures.sh as well.
    """

    def test_every_journal_is_digested(self):
        """Each tests-*.yml with a journal and a result log calls the script."""
        found = 0
        for path in sorted((ROOT / ".github" / "workflows").glob("tests-*.yml")):
            text = path.read_text(encoding="utf-8")
            if "result/full.log" in text and "journalctl" in text:
                found += 1
                with self.subTest(workflow=path.name):
                    self.assertIn("tests/print_failures.sh", text)
        self.assertGreater(found, 0)


if __name__ == "__main__":
    unittest.main()
