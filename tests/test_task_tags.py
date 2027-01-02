"""Tests of the tags of the tasks across the role.

The tags decide what ansible-playbook --tags runs, so the tests pin them:

- every task file under tasks/ is a YAML list that Ansible can read;
- every tag is a lower case word;
- tasks/main.yml gives every import the tags that the role documents, and only
  the first task (Gather facts) has no tags; the tags of all its tasks are the
  29 that the role knows;
- a dynamic include of tasks/main.yml with tags has the same tags in apply:,
  because the tags of an include_tasks reach only the include itself, not the
  tasks of the included file;
- a task in another file may use only tags that tasks/main.yml also has,
  because a tag that exists only in a nested file would run a fragment of the
  role without the tasks it depends on.

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
MAIN = TASKS / "main.yml"
BLOCK_KEYS = ("block", "rescue", "always")
IMPORT_KEYS = ("ansible.builtin.import_tasks", "import_tasks")
INCLUDE_KEYS = ("ansible.builtin.include_tasks", "include_tasks")

# The import (or include) of tasks/main.yml and its tags, in the order of the
# file. A change of a tag is a decision: change it here too.
EXPECTED_MAIN_TAGS = {
    "misc/normalize_users.yml": {"always"},
    "misc/generate_addresses.yml": {"always"},
    "backups/backup_before_deploy.yml": {"always"},
    "os/main.yml": {"os"},
    "security/fail2ban_early.yml": {"fail2ban", "security"},
    "mariadb/main.yml": {"mariadb"},
    "mariadb/dropins.yml": {"mariadb", "dns"},
    "dns/main.yml": {"dns", "poweradmin", "dyndns"},
    "security/ssl.yml": {"ssl", "security"},
    "dns/dnsdist_doh_switch.yml": {"ssl", "security", "dns", "httpd"},
    "kolab/main.yml": {"kolab", "users", "mail"},
    "kolab/options.yml": {"kolab", "users", "mail"},
    "misc/ftp.yml": {"ftp"},
    "httpd/main.yml": {
        "httpd",
        "dyndns",
        "kolab",
        "poweradmin",
        "wireguard",
        "webdav",
    },
    "systemd/hardening.yml": {"httpd", "ftp", "ldap", "security"},
    "mail/spamassassin.yml": {"spamassassin", "mail"},
    "security/antivirus.yml": {"antivirus", "security"},
    "misc/redis.yml": {"redis"},
    "mail/postfix.yml": {"postfix", "mail"},
    "mail/imapsync.yml": {"imapsync", "users", "mail"},
    "mail/dkim.yml": {"dkim", "mail"},
    "mail/dmarc.yml": {"dmarc", "mail"},
    "misc/mongodb.yml": {"mongodb"},
    "httpd/webdav.yml": {"webdav"},
    "httpd/userhosts.yml": {"httpd", "users"},
    "mariadb/ldap_login.yml": {"mariadb", "ldap", "users"},
    "wireguard/main.yml": {
        "wireguard",
        "dyndns",
        "poweradmin",
        "postfixadmin",
    },
    "httpd/force_https.yml": {
        "httpd",
        "ssl",
        "kolab",
        "dyndns",
        "poweradmin",
        "wireguard",
        "webdav",
    },
    "dns/poweradmin_check.yml": {"httpd", "dyndns", "poweradmin"},
    "backups/main.yml": {"backup"},
    "security/fail2ban.yml": {"fail2ban", "security"},
    "backups/restore.yml": {"always", "restore"},
    "security/aide_update.yml": {"aide"},
    "mail/imapsync_first_run.yml": {"imapsync", "users", "mail"},
}
MAIN_TAGS = {
    "always",
    "os",
    "mariadb",
    "dns",
    "poweradmin",
    "dyndns",
    "ssl",
    "security",
    "kolab",
    "users",
    "mail",
    "ftp",
    "httpd",
    "wireguard",
    "webdav",
    "spamassassin",
    "antivirus",
    "redis",
    "postfix",
    "imapsync",
    "dkim",
    "dmarc",
    "mongodb",
    "backup",
    "fail2ban",
    "ldap",
    "aide",
    "postfixadmin",
    "restore",
}


# PyYAML's SafeLoader does not know the Ansible tags (!vault, !unsafe), and the
# tests only need what they contain as a plain value. So load() composes the
# document (that needs no constructors), gives every node with such a tag the
# standard tag of its kind, and then builds the data with the same loader.
# Nothing is subclassed and no global state of PyYAML changes.
KIND_TAGS = {
    yaml.ScalarNode: "tag:yaml.org,2002:str",
    yaml.SequenceNode: "tag:yaml.org,2002:seq",
    yaml.MappingNode: "tag:yaml.org,2002:map",
}


def strip_ansible_tags(root):
    """Gives every node with a custom tag (!vault, !unsafe) the tag of its kind."""
    seen = set()
    pending = [root]
    while pending:
        node = pending.pop()
        if id(node) in seen:
            continue
        seen.add(id(node))
        if node.tag.startswith("!"):
            node.tag = KIND_TAGS[type(node)]
        if isinstance(node, yaml.SequenceNode):
            pending.extend(node.value)
        elif isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                pending.extend((key, value))


def load(path):
    """The content of a YAML file, an empty list for an empty file."""
    loader = yaml.SafeLoader(path.read_text(encoding="utf-8"))
    try:
        root = loader.get_single_node()
        if root is None:
            return []
        strip_ansible_tags(root)
        return loader.construct_document(root)
    finally:
        loader.dispose()


def as_list(value):
    """The value as a list: None is empty, a single value is wrapped."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def task_files():
    """All task files under tasks/, sorted."""
    return sorted(TASKS.rglob("*.yml"))


def walk(tasks):
    """Yields every task, the tasks in blocks, rescue and always too."""
    for task in tasks:
        if not isinstance(task, dict):
            continue
        yield task
        for key in BLOCK_KEYS:
            if isinstance(task.get(key), list):
                yield from walk(task[key])


def included_file(task):
    """The file that an import or include task loads, or None."""
    for key in IMPORT_KEYS + INCLUDE_KEYS:
        if key in task:
            value = task[key]
            return value.get("file") if isinstance(value, dict) else value
    return None


def include_arguments(task):
    """The arguments of a dynamic include, or None if it is not one."""
    for key in INCLUDE_KEYS:
        if key in task:
            return task[key]
    return None


class TaskTagsTest(unittest.TestCase):
    """Checks of the tags of the task files of the role."""

    def test_every_task_file_is_a_list(self):
        """Every task file is a YAML list."""
        files = task_files()
        self.assertGreater(len(files), 50)
        for path in files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertIsInstance(load(path), list)

    def test_tags_are_lower_case_words(self):
        """Every tag is a lower case word."""
        pattern = re.compile(r"[a-z][a-z0-9_-]*")
        for path in task_files():
            for task in walk(load(path)):
                for tag in as_list(task.get("tags")):
                    with self.subTest(file=str(path.relative_to(ROOT)), tag=tag):
                        self.assertIsInstance(tag, str)
                        self.assertRegex(tag, pattern)

    def test_main_files_have_the_documented_tags(self):
        """Each import of tasks/main.yml has the documented tags."""
        found = {}
        for task in load(MAIN):
            name = included_file(task)
            if name is not None:
                found[name] = set(as_list(task.get("tags")))
        self.assertEqual(list(EXPECTED_MAIN_TAGS), list(found))
        for name, tags in EXPECTED_MAIN_TAGS.items():
            with self.subTest(file=name):
                self.assertEqual(tags, found[name])

    def test_only_gather_facts_has_no_tags_in_main(self):
        """Only the Gather facts task of tasks/main.yml has no tags."""
        untagged = [task.get("name") for task in load(MAIN) if not task.get("tags")]
        self.assertEqual(["Gather facts"], untagged)

    def test_main_uses_exactly_the_known_tags(self):
        """The tags of tasks/main.yml are exactly the known ones."""
        used = set()
        for task in load(MAIN):
            used.update(as_list(task.get("tags")))
        self.assertEqual(MAIN_TAGS, used)

    def test_dynamic_includes_of_main_apply_their_tags(self):
        """A dynamic include of tasks/main.yml has its tags in apply too."""
        includes = [task for task in load(MAIN) if include_arguments(task) is not None]
        self.assertEqual(
            ["mail/imapsync.yml"], [included_file(task) for task in includes]
        )
        for task in includes:
            with self.subTest(include=included_file(task)):
                arguments = include_arguments(task)
                self.assertIsInstance(arguments, dict)
                applied = arguments.get("apply", {}).get("tags")
                self.assertTrue(task.get("tags"))
                self.assertEqual(
                    sorted(as_list(task["tags"])), sorted(as_list(applied))
                )

    def test_nested_files_use_only_tags_of_main(self):
        """A task of a nested file uses only tags that tasks/main.yml has."""
        offenders = []
        for path in task_files():
            if path == MAIN:
                continue
            for task in walk(load(path)):
                unknown = set(as_list(task.get("tags"))) - MAIN_TAGS
                if unknown:
                    offenders.append(
                        f"{path.relative_to(ROOT)}: {task.get('name')} "
                        f"uses {sorted(unknown)}"
                    )
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
