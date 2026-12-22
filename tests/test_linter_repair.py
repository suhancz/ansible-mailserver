"""Tests of the repair job of .github/workflows/linter.yml."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LinterRepairTest(unittest.TestCase):
    """The fixes of modes and line endings reach a protected branch."""

    def setUp(self):
        text = (ROOT / ".github/workflows/linter.yml").read_text(encoding="utf-8")
        self.job = text[text.index("  repair-script-modes:") : text.index("  lint:")]

    def test_a_refused_push_falls_back_to_a_branch_and_a_pull_request(self):
        """The push to the branch is tried first; main refuses it."""
        job = self.job
        first = job.index('if git push "$remote" "HEAD:refs/heads/$TARGET_BRANCH"')
        branch = job.index(
            'git push --force "$remote" "HEAD:refs/heads/$repair_branch"'
        )
        pull_request = job.index("gh pr create")
        self.assertLess(first, branch)
        self.assertLess(branch, pull_request)
        self.assertIn('--base "$TARGET_BRANCH" --head "$repair_branch"', job)
        self.assertIn('--ref "$repair_branch"', job)

    def test_the_job_may_open_a_pull_request(self):
        """The token needs the permission, and only this job has it."""
        self.assertIn("pull-requests: write", self.job)
        text = (ROOT / ".github/workflows/linter.yml").read_text(encoding="utf-8")
        self.assertEqual(text.count("pull-requests: write"), 1)


if __name__ == "__main__":
    unittest.main()
