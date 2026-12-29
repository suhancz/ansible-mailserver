"""Tests of the split of .github/workflows/linter.yml into included files."""

import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
INCLUDED = ("file-modes.yml", "duplicates.yml", "lint-report.yml")


def read(name):
    """Return the text of a workflow file."""
    return (WORKFLOWS / name).read_text(encoding="utf-8")


class LinterIncludesTest(unittest.TestCase):
    """The extra jobs of the linter are in included workflow files."""

    def test_the_linter_calls_the_included_files(self):
        """Each included file is called by a job of linter.yml."""
        text = read("linter.yml")
        for name in INCLUDED:
            self.assertIn("uses: ./.github/workflows/" + name, text)

    def test_the_linter_has_no_copy_of_the_moved_steps(self):
        """The mode script, the folder loop and the publishing are not repeated."""
        text = read("linter.yml")
        for moved in (
            "SCRIPT_MODE_CODE",
            "npx --yes jscpd",
            "bash tests/publish_ci_log.sh",
            "repair-file-modes-",
        ):
            self.assertNotIn(moved, text)

    def test_included_files_are_reusable_without_default_rights(self):
        """Every included file is called and gives no permission by default."""
        for name in INCLUDED:
            text = read(name)
            self.assertIn("  workflow_call:", text, name)
            self.assertIn("\npermissions: {}\n", text, name)

    def test_the_outputs_of_the_mode_file_are_read_by_the_linter(self):
        """The linter uses the commit and the two results of file-modes.yml."""
        modes = read("file-modes.yml")
        linter = read("linter.yml")
        for output in ("sha", "correct", "eol_correct"):
            self.assertIn("      " + output + ":\n", modes)
            self.assertIn("needs.file-modes.outputs." + output, linter)

    def test_the_duplicates_file_gives_the_log_and_the_flag(self):
        """The duplicates job reports the folders and fails on them."""
        text = read("duplicates.yml")
        self.assertIn("--jscpd-log jscpd-folders.log", text)
        self.assertIn("--fail-on-duplicates", text)
        self.assertIn("name: duplicates-log", text)


if __name__ == "__main__":
    unittest.main()
