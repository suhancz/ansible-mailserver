"""Tests of the repair job of .github/workflows/linter.yml."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LinterRepairTest(unittest.TestCase):
    """Two runs that repair the same branch do not fail each other."""

    def setUp(self):
        text = (ROOT / ".github/workflows/linter.yml").read_text(encoding="utf-8")
        self.job = text[text.index("  repair-script-modes:") : text.index("  lint:")]

    def test_the_branch_is_looked_at_before_the_commit_and_the_push(self):
        """The branch is fetched at the start, before the commit, before the push."""
        job = self.job
        self.assertEqual(job.count("if branch_moved; then"), 3)
        repair = job.index('REPAIR_SCRIPT_MODES=1 python3 -c "$SCRIPT_MODE_CODE"')
        commit = job.index("commit -m 'ci: apply the executable mode")
        push = job.index('git push "$remote" "HEAD:refs/heads/$TARGET_BRANCH"')
        looks = [i for i in range(len(job)) if job.startswith("if branch_moved", i)]
        self.assertTrue(looks[0] < repair < looks[1] < commit < push)
        self.assertLess(push, looks[2])

    def test_a_lost_race_for_the_branch_is_not_a_failure(self):
        """A push that is refused because the branch moved ends the job with 0."""
        job = self.job
        self.assertIn('if ! git push "$remote"', job)
        tail = job[job.index('if ! git push "$remote"') :]
        self.assertIn("newer run takes over", tail.split("exit 1")[0])

    def test_repairs_of_one_branch_run_one_at_a_time(self):
        """The group is per branch, and a waiting repair is not cancelled."""
        self.assertIn("repair-file-modes-", self.job)
        self.assertIn("cancel-in-progress: false", self.job)


if __name__ == "__main__":
    unittest.main()
