"""The jobs of the release workflow have the permissions they need."""

import unittest
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parent.parent / ".github/workflows/release.yml"


class ReleaseWorkflowPermissionsTest(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    def test_workflow_default_is_read_only(self):
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})

    def test_release_job_can_write(self):
        job = self.workflow["jobs"]["release"]
        self.assertEqual(job["permissions"]["contents"], "write")

    def test_sync_job_can_write(self):
        # It merges main into the maintenance branch; with the read-only
        # default the merge is refused after the release is published.
        job = self.workflow["jobs"]["sync-maintenance-branch"]
        self.assertEqual(job["permissions"]["contents"], "write")


if __name__ == "__main__":
    unittest.main()
