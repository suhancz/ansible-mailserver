"""Tests of the tags of every dynamic include in the role.

The tags of an include_tasks or include_role reach only the include itself,
not the tasks of the included file; apply: tags: gives them to those tasks.
Tasks inside a file that a tagged import_tasks loads inherit the tags of the
import (and of the enclosing blocks), so an include needs apply: only for the
tags that its tasks would not inherit anyway.

The test reads every file under tasks/, builds which tags each file inherits
from the files that import or include it, and checks every dynamic include:

- the tags of the include that the file does not inherit are in apply: tags,
  otherwise a run with --tags runs the include and skips its tasks;
- the tags in apply: are tags that select the include, otherwise the include
  is skipped when only those are selected.

The inheritance is the union over all files that load a file, so a file
loaded from two places is treated leniently. The tests read the files; nothing
runs. PyYAML is needed.
"""

import unittest

import test_task_tags as role_tags

ROLE_INCLUDE_KEYS = role_tags.INCLUDE_KEYS + (
    "ansible.builtin.include_role",
    "include_role",
)


def relative(path):
    """The name of a task file relative to the tasks directory."""
    return path.relative_to(role_tags.TASKS).as_posix()


def walk(tasks, block_tags=()):
    """Yields (task, tags of the enclosing blocks) for every task."""
    for task in tasks:
        if not isinstance(task, dict):
            continue
        yield task, set(block_tags)
        inner = set(block_tags) | set(role_tags.as_list(task.get("tags")))
        for key in role_tags.BLOCK_KEYS:
            if isinstance(task.get(key), list):
                yield from walk(task[key], inner)


def dynamic_arguments(task):
    """The arguments of an include or include_role task, or None."""
    for key in ROLE_INCLUDE_KEYS:
        if key in task:
            return task[key]
    return None


def applied_tags(task):
    """The tags that a dynamic include gives to its tasks with apply."""
    arguments = dynamic_arguments(task)
    if not isinstance(arguments, dict):
        return set()
    apply = arguments.get("apply")
    if not isinstance(apply, dict):
        return set()
    return set(role_tags.as_list(apply.get("tags")))


def target(task):
    """The fixed file name that a task loads, or None."""
    name = role_tags.included_file(task)
    if isinstance(name, str) and "{{" not in name and name.endswith(".yml"):
        return name
    return None


def read_role():
    """Returns the tasks of every file and the tags that each file inherits."""
    files = {relative(path): path for path in role_tags.task_files()}
    tasks = {}
    edges = []
    for name, path in files.items():
        tasks[name] = list(walk(role_tags.load(path)))
        for task, block_tags in tasks[name]:
            destination = target(task)
            if destination is None:
                continue
            if dynamic_arguments(task) is not None:
                passed = block_tags | applied_tags(task)
            else:
                passed = block_tags | set(role_tags.as_list(task.get("tags")))
            edges.append((name, destination, passed))
    inherited = {name: set() for name in files}
    changed = True
    while changed:
        changed = False
        for source, destination, passed in edges:
            if destination not in inherited:
                continue
            new = inherited[source] | passed
            if not new <= inherited[destination]:
                inherited[destination] |= new
                changed = True
    return tasks, inherited


def dynamic_includes():
    """Yields (file, task, block tags, tags inherited by the file)."""
    tasks, inherited = read_role()
    for name, found in tasks.items():
        for task, block_tags in found:
            if dynamic_arguments(task) is not None:
                yield name, task, block_tags, inherited[name]


class AllDynamicIncludesTest(unittest.TestCase):
    """Checks of the tags of every dynamic include of the role."""

    def test_the_role_has_dynamic_includes(self):
        """The search finds the known dynamic includes."""
        names = {(name, task.get("name")) for name, task, _, _ in dynamic_includes()}
        self.assertIn(("main.yml", "Set up the IMAP sync of the users"), names)
        self.assertIn(("dns/dyndns.yml", "Configure DynDNS subdomains"), names)
        self.assertGreaterEqual(len(names), 8)

    def test_tags_that_the_tasks_do_not_inherit_are_applied(self):
        """Tags of an include that its tasks do not inherit are in apply."""
        offenders = []
        for name, task, block_tags, inherited in dynamic_includes():
            own = set(role_tags.as_list(task.get("tags")))
            missing = own - block_tags - inherited - applied_tags(task)
            if missing:
                offenders.append(
                    f"{name}: {task.get('name')} needs apply tags {sorted(missing)}"
                )
        self.assertEqual([], offenders)

    def test_applied_tags_select_the_include(self):
        """Every tag in apply is a tag that selects the include."""
        offenders = []
        for name, task, block_tags, inherited in dynamic_includes():
            own = set(role_tags.as_list(task.get("tags")))
            useless = applied_tags(task) - own - block_tags - inherited
            if useless:
                offenders.append(
                    f"{name}: {task.get('name')} applies {sorted(useless)} "
                    "but the include lacks them"
                )
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
