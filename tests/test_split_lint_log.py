"""Unit tests of split_lint_log.py, which sits in the same folder."""

# pylint: disable=duplicate-code
# The test files of the scripts each keep their own small helpers, so that
# every file runs alone.

import importlib.util
import json
import os
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent / "split_lint_log.py"


def load_script():
    """Load the script as a module without running it."""
    spec = importlib.util.spec_from_file_location("split_lint_log", SCRIPT)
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


def record(command, exitval, stdout="", stderr=""):
    """Return one worker record."""
    return {"Command": command, "Exitval": exitval, "Stdout": stdout, "Stderr": stderr}


class SplitLintLogTest(unittest.TestCase):
    """Tests of the split of the worker results."""

    def setUp(self):
        """Load the script before every test."""
        self.module = load_script()

    def run_split(self, files, targets=()):
        """Split the given files and return the output folder content."""
        with tempfile.TemporaryDirectory() as root:
            for name, text in files.items():
                write(root, "in/" + name, text)
            out = os.path.join(root, "out")
            args = [os.path.join(root, "in"), out]
            for target in targets:
                args += ["--target", target]
            self.assertEqual(self.module.main(args), 0)
            result = {}
            for path in pathlib.Path(out).rglob("*"):
                if path.is_file():
                    result[str(path.relative_to(out))] = path.read_text()
            return result

    def test_one_file_per_linter_run(self):
        """Every record gets a log, a JSON file and an index entry."""
        data = json.dumps(
            [
                record("checkov -d .", 1, "Check: X FAILED"),
                record("yamllint a.yml", 0, "ok"),
            ]
        )
        name = "super-linter-worker-results-ANSIBLE.json"
        result = self.run_split({name: data})
        index = json.loads(result["index.json"])
        self.assertEqual([i["name"] for i in index], ["ANSIBLE-1", "ANSIBLE-2"])
        self.assertEqual([i["passed"] for i in index], [False, True])
        self.assertIn("Check: X FAILED", result["linters/ANSIBLE-1.log"])
        self.assertEqual(json.loads(result["linters/ANSIBLE-1.json"])["exit"], "1")

    def test_summary_lists_only_failures(self):
        """The summary names the failed runs and not the passed ones."""
        data = json.dumps([record("checkov -d .", 1), record("ok x", 0)])
        name = "super-linter-worker-results-A.json"
        summary = self.run_split({name: data})["lint.log"]
        self.assertIn("failed: 1", summary)
        self.assertIn("A-1 (checkov) exit 1", summary)
        self.assertNotIn("A-2 (ok)", summary)

    def test_json_lines_and_bad_files(self):
        """JSON lines are read and a file that is no JSON is skipped."""
        lines = (
            json.dumps(record("a b", 0)) + "\n" + json.dumps(record("c d", 2)) + "\n"
        )
        files = {
            "super-linter-worker-results-L.json": lines,
            "super-linter-worker-results-M.json": "not json",
        }
        index = json.loads(self.run_split(files)["index.json"])
        self.assertEqual(len(index), 2)

    def test_colour_codes_are_removed(self):
        """Colour codes do not reach the published text."""
        data = json.dumps([record("x y", 1, "\x1b[31mred\x1b[0m")])
        name = "super-linter-worker-results-C.json"
        text = self.run_split({name: data})["linters/C-1.log"]
        self.assertIn("red", text)
        self.assertNotIn("\x1b", text)

    def test_targets_are_confirmed_or_not(self):
        """A target is confirmed by the command lines that name it."""
        data = json.dumps([record("yamllint meta/main.yml", 0)])
        name = "super-linter-worker-results-Y.json"
        summary = self.run_split({name: data}, ["meta/main.yml", "other.j2"])[
            "lint.log"
        ]
        self.assertIn("meta/main.yml: yamllint exit 0", summary)
        self.assertIn("other.j2: not confirmed", summary)

    def test_masking_failure_withholds_text(self):
        """If masking fails, the text is not published."""
        self.module.MASK = pathlib.Path("/nonexistent/mask.sh")
        entries = self.module.collect("/nonexistent")
        self.assertEqual(entries, [])
        self.assertEqual(
            self.module.mask_text("secret"), "masking failed, text withheld"
        )


if __name__ == "__main__":
    unittest.main()
