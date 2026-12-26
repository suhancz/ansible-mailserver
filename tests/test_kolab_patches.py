"""Checks of the ported KolabScripts patches in files/kolab/patches.

The patches are applied to the Kolab 16 packages in CI (tests/kolab_patches.sh).
These checks run without the packages: the hunk headers must tell the truth
about their lines, and the role must apply every patch file and no other.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATCHES = ROOT / "files" / "kolab" / "patches"
TASKS = ROOT / "tasks" / "kolab" / "main.yml"
FILE_LINES = ("diff ", "index ", "--- ", "+++ ", "@@ ")


def line_count(part):
    """Return the line count of one side of a hunk header, like -12,5."""
    numbers = part[1:].split(",")
    return int(numbers[1]) if len(numbers) > 1 else 1


def hunk_counts(header):
    """Return the old and the new line count of a hunk header."""
    old, new = header.split()[1:3]
    return line_count(old), line_count(new)


def hunk_problems(text):
    """Return what is wrong with the hunks of a unified diff."""
    problems = []
    old_left = new_left = 0
    seen = False
    for number, line in enumerate(text.split("\n"), 1):
        if old_left or new_left:
            kind = line[:1]
            if kind == "\\":
                continue
            if kind in ("", " "):
                old_left -= 1
                new_left -= 1
            elif kind == "-":
                old_left -= 1
            elif kind == "+":
                new_left -= 1
            else:
                problems.append(f"line {number}: no hunk line")
                old_left = new_left = 0
            if old_left < 0 or new_left < 0:
                problems.append(f"line {number}: more lines than the header says")
                old_left = new_left = 0
        elif line.startswith("@@ "):
            old_left, new_left = hunk_counts(line)
            seen = True
        elif seen and line and not line.startswith(FILE_LINES):
            problems.append(f"line {number}: a line outside of a hunk")
    if old_left or new_left:
        problems.append("the last hunk has fewer lines than its header says")
    return problems


class KolabPatchesTest(unittest.TestCase):
    """The ported KolabScripts patches."""

    def patches(self):
        """Return the patch files, sorted by name."""
        return sorted(PATCHES.glob("*.patch"))

    def test_the_four_patches_are_there(self):
        """The directory holds the four ported patches and nothing else."""
        names = [path.name for path in self.patches()]
        self.assertEqual(
            [
                "canonification_via_uid_pykolab.patch",
                "canonification_via_uid_roundcube.patch",
                "canonification_via_uid_wap.patch",
                "validateAliasDomainPostfixVirtualFileBug2658.patch",
            ],
            names,
        )

    def test_every_hunk_has_the_lines_of_its_header(self):
        """The line counts in the hunk headers match the hunks."""
        for path in self.patches():
            text = path.read_text(encoding="utf-8")
            self.assertEqual([], hunk_problems(text), path.name)

    def test_the_check_finds_a_stray_line(self):
        """A line after the end of a hunk is reported."""
        text = "@@ -1,2 +1,2 @@\n a\n-b\n+c\n+d\n"
        self.assertEqual(["line 5: a line outside of a hunk"], hunk_problems(text))

    def test_the_check_finds_a_short_hunk(self):
        """A hunk with fewer lines than its header says is reported."""
        text = "@@ -1,3 +1,3 @@\n a\n"
        self.assertEqual(
            ["the last hunk has fewer lines than its header says"],
            hunk_problems(text),
        )

    def test_the_role_applies_every_patch_and_no_other(self):
        """The Kolab tasks name exactly the patch files of the directory."""
        tasks = TASKS.read_text(encoding="utf-8")
        used = {word for word in tasks.split() if word.endswith(".patch")}
        self.assertEqual({path.name for path in self.patches()}, used)
