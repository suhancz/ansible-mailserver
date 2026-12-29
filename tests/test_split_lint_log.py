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

    def test_the_summary_has_the_findings_of_a_failed_linter(self):
        """lint.log names the lines of a failure, so no run file has to be read."""
        stdout = (
            "In tests/a.sh line 49:\n"
            "ini() {\n"
            "^-- SC2329 (info): This function is never invoked.\n"
            "For more information:\n"
        )
        data = json.dumps(
            [record("shellcheck a.sh", 1, stdout), record("yamllint b.yml", 0, "ok")]
        )
        name = "super-linter-worker-results-BASH.json"
        summary = self.run_split({name: data})["lint.log"]
        self.assertIn("=== findings of the failed linters ===", summary)
        self.assertIn("BASH-1 (shellcheck):", summary)
        self.assertIn("  ^-- SC2329 (info): This function is never invoked.", summary)
        self.assertNotIn("ini() {", summary)
        self.assertNotIn("BASH-2", summary)

    def test_a_failure_without_a_known_pattern_gives_its_first_lines(self):
        """The excerpt is never empty for a failed run that printed something."""
        data = json.dumps([record("tool x", 3, "something odd\nsecond line")])
        name = "super-linter-worker-results-T.json"
        summary = self.run_split({name: data})["lint.log"]
        self.assertIn("  something odd", summary)

    def test_masking_failure_withholds_text(self):
        """If masking fails, the text is not published."""
        self.module.MASK = pathlib.Path("/nonexistent/mask.sh")
        entries = self.module.collect("/nonexistent")
        self.assertEqual(entries, [])
        self.assertEqual(
            self.module.mask_text("secret"), "masking failed, text withheld"
        )


TABLE = "| Total: | {files} | {lines} | 100 | {clones} | {dup} ({pct}%) | 5 (1%) |\n"

JSCPD_LOG = (
    "=== jscpd: .github (threshold 5) ===\n"
    "Using config from .github/linters/.jscpd.json\n"
    "Clone found (yaml)\n"
    " - actions/a.yml [262:7 - 269:24] (8 lines, 78 tokens)\n"
    "   workflows/b.yml [153:9 - 160:26]\n"
    + TABLE.format(files=13, lines=2486, clones=1, dup=160, pct="6.44")
    + "Found 1 clones.\n"
    "ERROR: jscpd found too many duplicates (6.4%) over threshold (5.0%)\n"
    "=== jscpd: defaults (threshold 5) ===\n"
    "No duplicates found.\n"
    + TABLE.format(files=1, lines=500, clones=0, dup=0, pct="0.00")
    + "=== jscpd: tasks (threshold 5) ===\n"
    + TABLE.format(files=9, lines=900, clones=2, dup=18, pct="2.00")
)


class JscpdFoldersTest(unittest.TestCase):
    """Tests of the report about the duplicates of every folder."""

    def setUp(self):
        """Load the script before every test."""
        self.module = load_script()

    def run_main(self, log, *flags):
        """Run the script on an empty input folder; return status and files."""
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "in"))
            if log is not None:
                write(root, "jscpd-folders.log", log)
            out = os.path.join(root, "out")
            args = [os.path.join(root, "in"), out]
            args += ["--jscpd-log", os.path.join(root, "jscpd-folders.log")]
            status = self.module.main(args + list(flags))
            files = {}
            for path in pathlib.Path(out).rglob("*"):
                if path.is_file():
                    files[str(path.relative_to(out))] = path.read_text()
            return status, files

    def test_the_worst_folder_comes_first_with_its_clones(self):
        """The JSON lists the folders by percent, with the two sides of a clone."""
        _, files = self.run_main(JSCPD_LOG)
        folders = json.loads(files["jscpd-folders.json"])
        self.assertEqual(
            [f["folder"] for f in folders], [".github", "tasks", "defaults"]
        )
        worst = folders[0]
        self.assertEqual((worst["percent"], worst["lines"]), (6.44, 2486))
        self.assertTrue(worst["over"])
        self.assertEqual(
            worst["clone_list"][0]["second"], "workflows/b.yml [153:9 - 160:26]"
        )
        self.assertFalse(folders[1]["over"])

    def test_the_summary_names_the_folders_over_the_threshold(self):
        """lint.log has a line for each folder over the threshold and its clones."""
        _, files = self.run_main(JSCPD_LOG)
        summary = files["lint.log"]
        self.assertIn("folders: 3, over the threshold: 1", summary)
        self.assertIn(".github: 6.44% over 5.0% (160 of 2486 lines, 1 clones)", summary)
        self.assertIn("actions/a.yml [262:7 - 269:24] <-> workflows/b.yml", summary)
        self.assertNotIn("defaults:", summary)

    def test_the_status_fails_only_with_the_flag(self):
        """A folder over the threshold fails the run when asked to."""
        self.assertEqual(self.run_main(JSCPD_LOG)[0], 0)
        self.assertEqual(self.run_main(JSCPD_LOG, "--fail-on-duplicates")[0], 1)

    def test_folders_under_the_threshold_pass(self):
        """Without an ERROR line and under the threshold the status is 0."""
        ok = JSCPD_LOG.split("=== jscpd: defaults")[1]
        log = "=== jscpd: defaults" + ok
        status, files = self.run_main(log, "--fail-on-duplicates")
        self.assertEqual(status, 0)
        self.assertIn("over the threshold: 0", files["lint.log"])
        self.assertIn("highest: tasks with 2.0%", files["lint.log"])

    def test_a_missing_or_empty_log_fails_with_the_flag(self):
        """No folder result means the check did not run, so it does not pass."""
        self.assertEqual(self.run_main(None, "--fail-on-duplicates")[0], 1)
        self.assertEqual(self.run_main("", "--fail-on-duplicates")[0], 1)

    def test_the_workflow_passes_the_log_and_the_flag(self):
        """The duplicates job gives the folder log to the script and fails on it."""
        root = pathlib.Path(__file__).resolve().parent.parent
        text = (root / ".github/workflows/duplicates.yml").read_text(encoding="utf-8")
        self.assertIn("--jscpd-log jscpd-folders.log", text)
        self.assertIn("--fail-on-duplicates", text)


if __name__ == "__main__":
    unittest.main()
