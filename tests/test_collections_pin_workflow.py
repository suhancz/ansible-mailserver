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
    """Nothing to change, what changed, or not changed because of an error."""

    def test_an_error_never_fails_the_job(self):
        """Every step that can fail goes on, so the job stays green."""
        for name in (
            "Download the collections from Galaxy",
            "Write the repositories and tags of what Galaxy installed",
            "Commit a changed file to the branch",
        ):
            self.assertIs(steps()[name].get("continue-on-error"), True, name)
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("::error::", text)
        self.assertNotIn("exit 1", text)

    def test_galaxy_without_an_answer_is_reported_not_failed(self):
        """No answer from Galaxy sets ok=false and the report names it."""
        run = steps()["Download the collections from Galaxy"]["run"]
        self.assertIn("echo 'ok=false'", run)
        report = steps()["Report that nothing was changed because of an error"]
        self.assertIn("Galaxy did not answer in 3 attempts", report["run"])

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

    def test_the_report_names_the_step_that_failed(self):
        """The last step always runs, warns and reads each outcome."""
        all_steps = steps()
        name = "Report that nothing was changed because of an error"
        report = all_steps[name]
        self.assertEqual(report["if"], "${{ always() }}")
        self.assertIn("::warning::", report["run"])
        self.assertIn("requirements-git.yml was not changed", report["run"])
        for step_id in ("galaxy", "pin", "commit"):
            self.assertIn(f"steps.{step_id}.outcome", str(report["env"]))
        self.assertEqual(list(all_steps)[-1], name)


if __name__ == "__main__":
    unittest.main()
