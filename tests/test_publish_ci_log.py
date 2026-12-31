"""Tests of the commit header that tests/publish_ci_log.sh writes.

The script publishes to a bare repository in a temporary directory; nothing
leaves the machine.
"""

import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
SCRIPT = os.path.join(HERE, "publish_ci_log.sh")


def git(*args, cwd):
    """Run git and return its output without the trailing newline."""
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


class PublishCiLogHeaderTest(unittest.TestCase):
    """The header of a log commit names the branch that the run tested."""

    def setUp(self):
        # The folder is removed by addCleanup, not by a with block
        tmp = tempfile.TemporaryDirectory()  # pylint: disable=consider-using-with
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.remote = os.path.join(self.root, "remote.git")
        git("init", "-q", "--bare", self.remote, cwd=self.root)

    def publish(self, message, environ=None):
        """Publish one text log with the given message and environment."""
        source = tempfile.mkdtemp(dir=self.root)
        with open(os.path.join(source, "lint.log"), "w", encoding="utf-8") as stream:
            stream.write("a\n")
        env = dict(os.environ, CI_LOG_REMOTE=self.remote, CI_LOG_FORMAT="text")
        for name in ("CI_LOG_RUN_BRANCH", "GITHUB_HEAD_REF", "GITHUB_REF_NAME"):
            env.pop(name, None)
        env.update(environ or {})
        result = subprocess.run(
            ["bash", SCRIPT, source, message],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def header(self):
        """Return the header of the newest commit on the log branch."""
        return git("log", "-1", "--format=%s", "ci-results", cwd=self.remote)

    def test_the_run_branch_ends_the_header(self):
        """The branch of the run is added in parentheses."""
        self.publish("Lint results of abc", {"CI_LOG_RUN_BRANCH": "feature/kolab"})
        self.assertEqual(self.header(), "Lint results of abc (feature/kolab)")

    def test_the_branch_is_not_added_twice(self):
        """A header that has the branch already stays as it is."""
        self.publish(
            "Lint results of abc (feature/kolab)",
            {"CI_LOG_RUN_BRANCH": "feature/kolab"},
        )
        self.assertEqual(self.header(), "Lint results of abc (feature/kolab)")

    def test_the_body_stays_below_the_header(self):
        """Only the first line of the message changes."""
        self.publish("Header\n\nBody line", {"CI_LOG_RUN_BRANCH": "main"})
        self.assertEqual(self.header(), "Header (main)")
        body = git("log", "-1", "--format=%b", "ci-results", cwd=self.remote)
        self.assertEqual(body, "Body line")

    def test_the_ref_name_of_the_runner_is_used_without_a_run_branch(self):
        """GITHUB_REF_NAME names the branch when nothing else is set."""
        self.publish(
            "Tests of abc",
            {"GITHUB_HEAD_REF": "", "GITHUB_REF_NAME": "feature/release-2.8"},
        )
        self.assertEqual(self.header(), "Tests of abc (feature/release-2.8)")

    def test_without_a_branch_the_header_is_unchanged(self):
        """No branch variable means no suffix."""
        self.publish("Tests of abc")
        self.assertEqual(self.header(), "Tests of abc")


if __name__ == "__main__":
    unittest.main()
