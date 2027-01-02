"""The Kolab branch is the 3.x line: a merge of main must not bring VERSION back to 2.x."""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LABEL = re.compile(r"\A3\.\d+\.\d+(-rc\.\d+)?\Z")


def version():
    """The one line of VERSION, without the line ending."""
    return (ROOT / "VERSION").read_text(encoding="utf-8").strip()


class KolabVersionTest(unittest.TestCase):
    """VERSION and the top of CHANGELOG.md name the 3.x line."""

    def test_version_is_a_3_label(self):
        """A merge of main (2.x) that overwrites VERSION fails here."""
        self.assertRegex(version(), LABEL)

    def test_version_has_one_line_and_no_spaces(self):
        """The release workflow reads the file as it is."""
        text = (ROOT / "VERSION").read_text(encoding="utf-8")
        self.assertEqual(text, version() + "\n")

    def test_the_first_section_of_the_changelog_is_this_version(self):
        """The newest heading of CHANGELOG.md is the version without -rc."""
        headings = re.findall(
            r"^## (\S+)$",
            (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
        self.assertTrue(headings)
        self.assertEqual(headings[0], version().split("-")[0])


if __name__ == "__main__":
    unittest.main()
