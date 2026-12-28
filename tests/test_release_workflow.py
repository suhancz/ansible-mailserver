"""The jobs of the release workflow have the permissions they need."""

import unittest
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parent.parent / ".github/workflows/release.yml"


class ReleaseWorkflowPermissionsTest(unittest.TestCase):
    """Permissions, triggers and the environment of the release workflow."""

    def setUp(self):
        """Read the workflow."""
        self.workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    def test_workflow_default_is_read_only(self):
        """A job gets write access only by asking for it."""
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})

    def test_release_job_can_write(self):
        """The job that makes the tag and the release can write."""
        job = self.workflow["jobs"]["release"]
        self.assertEqual(job["permissions"]["contents"], "write")

    def test_sync_job_can_write(self):
        """The merge into the maintenance branch needs write access.

        With the read-only default the merge is refused after the release
        is published.
        """
        job = self.workflow["jobs"]["sync-maintenance-branch"]
        self.assertEqual(job["permissions"]["contents"], "write")

    def test_sync_job_uses_the_app_of_the_automation_environment(self):
        """The sync job takes the key of the GitHub App from `automation`.

        The environment is limited to main and holds the variable APP_ID and
        the secret APP_PRIVATE_KEY of the App that may push to the protected
        maintenance branch. Without the variable the job falls back to the
        token of the workflow.
        """
        job = self.workflow["jobs"]["sync-maintenance-branch"]
        self.assertEqual(job["environment"], "automation")
        token, merge = job["steps"]
        self.assertTrue(token["uses"].startswith("actions/create-github-app-token@"))
        self.assertEqual(token["if"], "vars.APP_ID != ''")
        self.assertEqual(token["with"]["app-id"], "${{ vars.APP_ID }}")
        self.assertEqual(token["with"]["private-key"], "${{ secrets.APP_PRIVATE_KEY }}")
        self.assertEqual(token["with"]["permission-contents"], "write")
        self.assertEqual(
            merge["with"]["github-token"],
            "${{ steps." + token["id"] + ".outputs.token || github.token }}",
        )

    def test_release_job_has_no_environment(self):
        """The key of the App reaches the sync job only."""
        self.assertNotIn("environment", self.workflow["jobs"]["release"])

    def test_only_main_publishes_on_push(self):
        """A push to the maintenance branch does not publish a release.

        A push to feature/release-2.x that changed VERSION once published
        2.9.3 by accident. The branch is synced from main. PyYAML reads the
        key `on` as True.
        """
        triggers = self.workflow[True]
        self.assertEqual(triggers["push"]["branches"], ["main"])
        self.assertIn("workflow_dispatch", triggers)


if __name__ == "__main__":
    unittest.main()
