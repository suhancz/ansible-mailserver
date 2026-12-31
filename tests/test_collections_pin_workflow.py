"""The pin workflow prints one of three results on every run."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/collections-pin.yml"


def steps():
    """The steps of the pin job by name."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return {step["name"]: step for step in document["jobs"]["pin"]["steps"]}


class CollectionsPinWorkflowTest(unittest.TestCase):
    """Nothing to change, what changed, or the failure."""

    def test_galaxy_failure_fails_the_job(self):
        """No answer from Galaxy is an error and exit 1, not a note."""
        run = steps()["Download the collections from Galaxy"]["run"]
        self.assertIn("::error::Galaxy did not answer", run)
        self.assertTrue(run.rstrip().endswith("exit 1"))

    def test_no_step_is_skipped_by_an_output(self):
        """A failed download stops the job; no step hides behind an output."""
        for name, step in steps().items():
            self.assertNotIn("outputs.ok", str(step.get("if", "")), name)
        self.assertNotIn("ok=", WORKFLOW.read_text(encoding="utf-8"))

    def test_the_installed_collections_are_listed(self):
        """A successful download prints what Galaxy installed."""
        run = steps()["Download the collections from Galaxy"]["run"]
        self.assertIn("ansible-galaxy collection list", run)

    def test_up_to_date_and_changed_are_printed_and_summarised(self):
        """Both results go to the log and to the job summary."""
        run = steps()["Commit a changed file to the branch"]["run"]
        self.assertIn("GITHUB_STEP_SUMMARY", run)
        self.assertIn("Nothing to change: requirements-git.yml is up to date.", run)
        self.assertIn("requirements-git.yml changed:", run)
        self.assertIn("git diff -- collections/requirements-git.yml | tee", run)
        self.assertIn("Committed the change to", run)
        self.assertIn("not committed, a newer run takes over", run)

    def test_a_failed_step_is_named(self):
        """The last step runs on failure and reads the outcome of each step."""
        all_steps = steps()
        report = all_steps["Report a failure"]
        self.assertEqual(report["if"], "${{ failure() }}")
        self.assertIn("::error::", report["run"])
        for step_id in ("galaxy", "pin", "commit"):
            self.assertIn(f"steps.{step_id}.outcome", str(report["env"]))
        self.assertEqual(list(all_steps)[-1], "Report a failure")


if __name__ == "__main__":
    unittest.main()
