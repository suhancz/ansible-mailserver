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
        argvs = [t["ansible.builtin.command"]["argv"] for t in tasks
                 if "ansible.builtin.command" in t]
        for argv in argvs:
            self.assertFalse({"download", "--source"} <= set(argv), argv)

    def test_the_source_rpm_is_named_by_dnf_and_downloaded_by_url(self):
        """The name comes from the sourcerpm of the kolab-16 package."""
        tasks = yaml.safe_load(REBUILD.read_text(encoding="utf-8"))
        by_module = {
            next(k for k in t if k.startswith("ansible.builtin.")): t
            for t in tasks
            if t["name"].startswith(("Name the source", "Download the source"))
        }
        argv = by_module["ansible.builtin.command"]["ansible.builtin.command"]["argv"]
        self.assertIn("repoquery", argv)
        self.assertIn("kolab-16", argv)
        self.assertIn("%{sourcerpm}", argv)
        url = by_module["ansible.builtin.get_url"]["ansible.builtin.get_url"]["url"]
        self.assertTrue(url.startswith("{{ kolab_source_url }}/"))

    def test_the_url_is_the_src_directory_of_the_kolab_mirror(self):
        """The variable ends in src and names the major version of the OS."""
        text = " ".join(SERIES.read_text(encoding="utf-8").split())
        self.assertIn(
            "kolab_source_url: >- https://mirror.apheleia-it.ch/repos/Kolab:/16/"
            "CentOS_{{ ansible_facts.distribution_major_version }}/src",
            text,
        )


if __name__ == "__main__":
    unittest.main()
