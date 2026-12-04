"""Tests of tests/ci_log_to_json.py."""

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ci_log_to_json  # noqa: E402  pylint: disable=wrong-import-position

SAMPLE = """result of all tests: failure
tested commit: 0123abc
run: https://example.test/run/1

=== Excerpt: failures and recap ===
12:fatal: [host]: FAILED! => {}

=== Full log (masked) ===
TASK [role : Install packages] ***
fatal: [host]: FAILED! => {"msg": "no route"}
host                       : ok=3    changed=1    unreachable=0    failed=1
systemd state: running
##### STAGE: setup
plain line
"""


class ConvertTest(unittest.TestCase):
    """The structure of the converted document."""

    def setUp(self):
        self.document = ci_log_to_json.convert(SAMPLE, "test.log")

    def test_meta(self):
        """The header lines become the meta dict."""
        self.assertEqual(self.document["meta"]["tested commit"], "0123abc")
        self.assertEqual(
            self.document["meta"]["result of all tests"], "failure"
        )

    def test_events(self):
        """Tasks, failures, recaps, states and stages are events."""
        kinds = [event["kind"] for event in self.document["events"]]
        self.assertEqual(
            kinds, ["task", "fatal", "recap", "systemd_state", "stage"]
        )
        recap = self.document["events"][2]
        self.assertEqual(recap["failed"], 1)
        self.assertEqual(recap["ok"], 3)

    def test_summary(self):
        """The summary counts the events and notes the failure."""
        self.assertTrue(self.document["summary"]["failed"])
        self.assertEqual(self.document["summary"]["events"]["fatal"], 1)

    def test_excerpt_dropped(self):
        """The excerpt section is replaced by the events."""
        titles = [section["title"] for section in self.document["sections"]]
        self.assertEqual(titles, ["Full log (masked)"])
        self.assertEqual(
            self.document["summary"]["dropped_sections"],
            ["Excerpt: failures and recap"],
        )

    def test_key_order(self):
        """The small, useful keys come before the long text."""
        self.assertEqual(
            list(self.document),
            ["source", "meta", "summary", "events", "sections"],
        )


class TreeTest(unittest.TestCase):
    """The conversion of a directory."""

    def test_convert_tree(self):
        """Text logs become JSON; logs with a JSON file are left alone."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.log").write_text(SAMPLE, encoding="utf-8")
            (root / "b.log").write_text("x: y\n", encoding="utf-8")
            (root / "b.json").write_text("{}\n", encoding="utf-8")
            done = ci_log_to_json.convert_tree(root)
            self.assertEqual([path.name for path in done], ["a.json"])
            self.assertFalse((root / "a.log").exists())
            self.assertTrue((root / "b.log").exists())
            loaded = json.loads((root / "a.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded["source"], "a.log")

    def test_keep_text(self):
        """--keep-text keeps the text file."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.log").write_text(SAMPLE, encoding="utf-8")
            code = ci_log_to_json.main([str(root), "--keep-text"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "a.log").exists())
            self.assertTrue((root / "a.json").exists())


if __name__ == "__main__":
    unittest.main()
