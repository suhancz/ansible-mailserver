"""The rebuild of the Kolab PHP packages takes the source packages by URL."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SERIES = ROOT / "tasks/kolab/php_kolabformat.yml"
REBUILD = ROOT / "tasks/kolab/rebuild_kolab_package.yml"


def task_names(path):
    """Return the names of the tasks of a file, blocks and rescues included."""
    names = []
    stack = yaml.safe_load(path.read_text(encoding="utf-8"))
    while stack:
        task = stack.pop()
        names.append(task.get("name", ""))
        for key in ("block", "rescue", "always"):
            stack.extend(task.get(key, []))
    return names


class KolabRebuildTest(unittest.TestCase):
    """No source repository is enabled and the source RPM is downloaded."""

    def test_no_source_repository_is_enabled(self):
        """The Kolab source repositories have no repodata (404 in CI)."""
        text = SERIES.read_text(encoding="utf-8")
        self.assertNotIn("dnf_config_manager", text)
        self.assertNotIn("Enable the source repositories", task_names(SERIES))

    def test_dnf_download_source_is_not_used(self):
        """dnf download --source needs a source repository, which has no data."""
        tasks = yaml.safe_load(REBUILD.read_text(encoding="utf-8"))
        argvs = [
            t["ansible.builtin.command"]["argv"]
            for t in tasks
            if "ansible.builtin.command" in t
        ]
        for argv in argvs:
            self.assertFalse({"download", "--source"} <= set(argv), argv)

    def test_the_source_rpm_is_named_by_dnf_repoquery(self):
        """The name comes from the sourcerpm of the kolab-16 package."""
        tasks = yaml.safe_load(REBUILD.read_text(encoding="utf-8"))
        task = next(t for t in tasks if t["name"].startswith("Name the source"))
        argv = task["ansible.builtin.command"]["argv"]
        self.assertIn("repoquery", argv)
        self.assertIn("kolab-16", argv)
        self.assertIn("%{sourcerpm}", argv)

    def test_the_url_comes_from_repoquery_and_get_url_downloads_it(self):
        """dnf download finds no .src of a binary repository (CI, 2026-12-31)."""
        tasks = yaml.safe_load(REBUILD.read_text(encoding="utf-8"))
        task = next(t for t in tasks if t["name"].startswith("Get the URL"))
        argv = task["ansible.builtin.command"]["argv"]
        self.assertEqual(argv[:3], ["dnf", "-q", "repoquery"])
        self.assertEqual(argv[argv.index("--repo") + 1], "kolab-16")
        self.assertIn("--location", argv)
        self.assertEqual(task["register"], "kolab_srpm_url")
        download = next(t for t in tasks if t["name"].startswith("Download the source"))
        self.assertEqual(
            download["ansible.builtin.get_url"]["url"],
            "{{ kolab_srpm_url.stdout_lines | first }}",
        )

    def test_no_task_runs_dnf_download(self):
        """The failing command is gone."""
        text = REBUILD.read_text(encoding="utf-8")
        tasks = yaml.safe_load(text)
        for task in tasks:
            argv = task.get("ansible.builtin.command", {}).get("argv", [])
            self.assertNotIn("download", argv, task["name"])


if __name__ == "__main__":
    unittest.main()
