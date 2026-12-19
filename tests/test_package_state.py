"""Tests of the state of the packages that the tasks install.

A package task asks for mailserver_package_state (defaults/main.yml), never
for a fixed latest: in a container that is not at the image build the packages
of the image stay. The tests read the files; nothing runs.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
DEFAULTS = ROOT / "defaults" / "main.yml"


def task_lines():
    """The lines of the task files that are not comments, with their place."""
    for path in sorted(TASKS.rglob("*.yml")):
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), 1):
            if not line.lstrip().startswith("#"):
                yield f"{path.relative_to(ROOT)}:{number}", line


class PackageStateTest(unittest.TestCase):
    """Checks of the package tasks and of the variable they use."""

    def test_no_task_asks_for_a_fixed_latest(self):
        """No task file has state: latest, they use the variable."""
        found = [
            place
            for place, line in task_lines()
            if re.search(r"state:\s*latest\b", line)
        ]
        self.assertEqual([], found)

    def test_the_python_upgrade_follows_the_variable(self):
        """pip gets --upgrade only through the variable."""
        for place, line in task_lines():
            if "--upgrade" in line:
                self.assertIn("mailserver_package_state", line, place)

    def test_the_variable_is_present_only_in_a_container_after_the_build(self):
        """present in a container that is not at the image build, else latest."""
        text = DEFAULTS.read_text(encoding="utf-8")
        match = re.search(
            r"^mailserver_package_state: >-\n((?:  .*\n)+)", text, re.MULTILINE
        )
        self.assertIsNotNone(match)
        expression = " ".join(match.group(1).split())
        self.assertIn("mailserver_container", expression)
        self.assertIn("not (mailserver_image_build", expression)
        self.assertIn("'present' if", expression)
        self.assertTrue(expression.endswith("else 'latest' }}"))


if __name__ == "__main__":
    unittest.main()
