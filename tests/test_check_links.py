"""Unit tests of check_links.py, which sits in the same folder."""

# pylint: disable=duplicate-code
# The test files of the scripts each keep their own small helpers, so that
# every file runs alone.

import importlib.util
import os
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent / "check_links.py"
ROOT = SCRIPT.parents[1]


def load_script():
    """Load the script as a module without running it."""
    spec = importlib.util.spec_from_file_location("check_links", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(root, name, text):
    """Write a file below the root and create its folders."""
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(text)


class CheckLinksTest(unittest.TestCase):
    """Tests of the Markdown link check."""

    def setUp(self):
        """Load the script before every test."""
        self.module = load_script()

    def test_valid_links_pass(self):
        """Links to existing files and headings pass."""
        with tempfile.TemporaryDirectory() as root:
            write(root, "a.md", "[b](sub/b.md#some-heading) [s](#top)\n# Top\n")
            write(root, "sub/b.md", "# Some `Heading`\n[a](../a.md#top)\n")
            self.assertEqual(self.module.check(root), [])

    def test_missing_file_and_anchor_fail(self):
        """A missing file and a missing heading are both reported."""
        with tempfile.TemporaryDirectory() as root:
            write(root, "a.md", "[x](gone.md) [y](b.md#nope)\n")
            write(root, "b.md", "# Real\n")
            self.assertEqual(len(self.module.check(root)), 2)

    def test_code_and_urls_are_ignored(self):
        """Code spans, code fences and web links are not checked."""
        with tempfile.TemporaryDirectory() as root:
            lines = ["`[x](gone.md)`", "```", "[y](gone.md)", "```"]
            lines.append("[z](https://example.com/q)")
            write(root, "a.md", "\n".join(lines) + "\n")
            self.assertEqual(self.module.check(root), [])

    def test_symlink_resolves_from_real_directory(self):
        """A link in a symlinked file resolves from the real directory."""
        with tempfile.TemporaryDirectory() as root:
            write(root, "src/a.md", "[b](b.md)\n")
            write(root, "src/b.md", "# B\n")
            live = os.path.join(root, "live")
            os.makedirs(live)
            target = os.path.join(root, "src", "a.md")
            os.symlink(target, os.path.join(live, "a.md"))
            self.assertEqual(self.module.check(root), [])

    def test_repository_links_resolve(self):
        """Every relative link of this repository resolves."""
        self.assertEqual(self.module.check(str(ROOT)), [])


if __name__ == "__main__":
    unittest.main()
