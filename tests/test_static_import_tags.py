"""Tests of the tag inheritance of static imports.

Two kinds of tests:

- Files of the role: every import_tasks and include_tasks with a fixed file
  name points to a file that exists, and an import_tasks (static) has no loop,
  which Ansible does not allow.
- Ansible itself: a small playbook in a temporary directory is listed and run
  with ansible-playbook and --tags. It shows that the tasks of a static import
  inherit the tags of the import and of its blocks, that the tasks of a plain
  dynamic include do not inherit the tags of the include, that apply: gives
  them, and that a dynamic include inside a tagged static import runs its
  tasks with the tags of the import. The last one is what
  tests/test_all_dynamic_includes.py relies on. These tests are skipped
  without ansible-playbook; the CI job static-tags installs it.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

import test_task_tags as role_tags

STATIC_KEYS = role_tags.IMPORT_KEYS
LOOP_KEYS = ("loop", "with_items", "with_list", "with_dict", "with_fileglob")
ANSIBLE = shutil.which("ansible-playbook")

FIXTURE = {
    "playbook.yml": """
        - hosts: localhost
          gather_facts: false
          tasks:
            - name: import static
              ansible.builtin.import_tasks: static.yml
              tags: alpha
            - name: include plain
              ansible.builtin.include_tasks: plain.yml
              tags: beta
            - name: include applied
              ansible.builtin.include_tasks:
                file: applied.yml
                apply:
                  tags: gamma
              tags: gamma
            - name: import outer
              ansible.builtin.import_tasks: outer.yml
              tags: delta
        """,
    "static.yml": """
        - name: static plain
          ansible.builtin.debug:
            msg: x
        - name: static own
          ansible.builtin.debug:
            msg: x
          tags: own
        - name: static block
          tags: blk
          block:
            - name: static in block
              ansible.builtin.debug:
                msg: x
        """,
    "plain.yml": """
        - name: task of plain include
          ansible.builtin.debug:
            msg: x
        """,
    "applied.yml": """
        - name: task of applied include
          ansible.builtin.debug:
            msg: x
        """,
    "outer.yml": """
        - name: include inner
          ansible.builtin.include_tasks: inner.yml
        """,
    "inner.yml": """
        - name: task of inner include
          ansible.builtin.debug:
            msg: x
        """,
}


def included_names(task):
    """(is it a static import, file name) of an import or include, or None."""
    for key in STATIC_KEYS + role_tags.INCLUDE_KEYS:
        if key in task:
            value = task[key]
            name = value.get("file") if isinstance(value, dict) else value
            return key in STATIC_KEYS, name
    return None


class RoleIncludesTest(unittest.TestCase):
    """Checks of the imports and includes of the files of the role."""

    def test_included_files_exist(self):
        """Every import and include with a fixed file name finds its file."""
        missing = []
        for path in role_tags.task_files():
            for task in role_tags.walk(role_tags.load(path)):
                found = included_names(task)
                if found is None:
                    continue
                name = found[1]
                if not isinstance(name, str) or "{{" in name:
                    continue
                if not (
                    (role_tags.TASKS / name).is_file() or (path.parent / name).is_file()
                ):
                    missing.append(f"{path.relative_to(role_tags.ROOT)}: {name}")
        self.assertEqual([], missing)

    def test_static_imports_have_no_loop(self):
        """A static import has no loop, which Ansible does not allow."""
        looped = []
        for path in role_tags.task_files():
            for task in role_tags.walk(role_tags.load(path)):
                found = included_names(task)
                if found is None or not found[0]:
                    continue
                if any(key in task for key in LOOP_KEYS):
                    looped.append(
                        f"{path.relative_to(role_tags.ROOT)}: {task.get('name')}"
                    )
        self.assertEqual([], looped)


@unittest.skipUnless(ANSIBLE, "ansible-playbook is not installed")
class AnsibleTagInheritanceTest(unittest.TestCase):
    """Runs a small playbook with ansible-playbook and looks at the tags."""

    @classmethod
    def setUpClass(cls):
        # mkdtemp plus addClassCleanup: the directory has to live as long as
        # the class, so a with block does not fit; the cleanup removes it.
        cls.directory = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.directory, ignore_errors=True)
        for name, text in FIXTURE.items():
            path = pathlib.Path(cls.directory) / name
            path.write_text(textwrap.dedent(text).lstrip(), encoding="utf-8")

    def ansible(self, *arguments):
        """Runs ansible-playbook on the playbook, returns its output."""
        environment = dict(
            os.environ,
            ANSIBLE_NOCOLOR="1",
            ANSIBLE_LOCALHOST_WARNING="False",
            ANSIBLE_HOME=self.directory,
            ANSIBLE_LOCAL_TEMP=f"{self.directory}/tmp",
        )
        result = subprocess.run(
            [
                ANSIBLE,
                "-i",
                "localhost,",
                "-c",
                "local",
                "-e",
                "ansible_python_interpreter=" + sys.executable,
                *arguments,
                "playbook.yml",
            ],
            cwd=self.directory,
            env=environment,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        return result.stdout

    def listed(self, tag):
        """The tasks that --list-tasks shows for a tag, with their tags."""
        tasks = {}
        pattern = re.compile(r"^\s+(.+?)\s+TAGS: \[(.*)\]\s*$")
        for line in self.ansible("--list-tasks", "--tags", tag).splitlines():
            match = pattern.match(line)
            if match and not match.group(1).startswith("play #"):
                tasks[match.group(1)] = {
                    item.strip() for item in match.group(2).split(",")
                }
        return tasks

    def test_import_tags_reach_all_imported_tasks(self):
        """The tags of a static import reach every task that it imports."""
        tasks = self.listed("alpha")
        for name in ("static plain", "static own", "static in block"):
            with self.subTest(task=name):
                self.assertIn(name, tasks)
                self.assertIn("alpha", tasks[name])
        self.assertNotIn("include plain", tasks)

    def test_own_tag_selects_only_its_task(self):
        """The own tag of an imported task selects only that task."""
        tasks = self.listed("own")
        self.assertEqual(["static own"], list(tasks))
        self.assertEqual({"alpha", "own"}, tasks["static own"])

    def test_block_tag_reaches_the_tasks_of_the_block(self):
        """The tag of a block reaches the tasks inside the block."""
        tasks = self.listed("blk")
        self.assertEqual(["static in block"], list(tasks))
        self.assertEqual({"alpha", "blk"}, tasks["static in block"])

    def test_tags_of_a_dynamic_include_stop_at_the_include(self):
        """The tags of a plain dynamic include do not reach its tasks."""
        output = self.ansible("--tags", "beta,gamma")
        self.assertIn("TASK [include plain]", output)
        self.assertNotIn("TASK [task of plain include]", output)

    def test_apply_gives_the_tags_to_the_included_tasks(self):
        """The apply keyword gives the tags to the included tasks."""
        output = self.ansible("--tags", "beta,gamma")
        self.assertIn("TASK [include applied]", output)
        self.assertIn("TASK [task of applied include]", output)

    def test_include_in_a_tagged_import_runs_its_tasks(self):
        """A dynamic include in a tagged static import runs its tasks."""
        output = self.ansible("--tags", "delta")
        self.assertIn("TASK [include inner]", output)
        self.assertIn("TASK [task of inner include]", output)


if __name__ == "__main__":
    unittest.main()
