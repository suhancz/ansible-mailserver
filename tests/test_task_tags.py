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
    "mariadb/main.yml": {"mariadb"},
    "dns/main.yml": {"dns", "poweradmin", "dyndns"},
    "security/ssl.yml": {"ssl", "security"},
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
    "mail/spamassassin.yml": {"spamassassin", "mail"},
    "security/antivirus.yml": {"antivirus", "security"},
    "misc/redis.yml": {"redis"},
    "mail/postfix.yml": {"postfix", "mail"},
    "mail/imapsync.yml": {"imapsync", "users", "mail"},
    "mail/dkim.yml": {"dkim", "mail"},
    "mail/dmarc.yml": {"dmarc", "mail"},
    "misc/mongodb.yml": {"mongodb"},
    "httpd/webdav.yml": {"webdav"},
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


class Loader(yaml.SafeLoader):
    """Reads the Ansible YAML tags (!vault, !unsafe) as plain values."""


def _plain(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


Loader.add_multi_constructor("!", _plain)


def load(path):
    data = yaml.load(path.read_text(encoding="utf-8"), Loader=Loader)
    return [] if data is None else data


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def task_files():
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
    def test_every_task_file_is_a_list(self):
        files = task_files()
        self.assertGreater(len(files), 50)
        for path in files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertIsInstance(load(path), list)

    def test_tags_are_lower_case_words(self):
        pattern = re.compile(r"[a-z][a-z0-9_-]*")
        for path in task_files():
            for task in walk(load(path)):
                for tag in as_list(task.get("tags")):
                    with self.subTest(
                        file=str(path.relative_to(ROOT)), tag=tag
                    ):
                        self.assertIsInstance(tag, str)
                        self.assertRegex(tag, pattern)

    def test_main_files_have_the_documented_tags(self):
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
        untagged = [
            task.get("name") for task in load(MAIN) if not task.get("tags")
        ]
        self.assertEqual(["Gather facts"], untagged)

    def test_main_uses_exactly_the_known_tags(self):
        used = set()
        for task in load(MAIN):
            used.update(as_list(task.get("tags")))
        self.assertEqual(MAIN_TAGS, used)

    def test_dynamic_includes_of_main_apply_their_tags(self):
        includes = [
            task
            for task in load(MAIN)
            if include_arguments(task) is not None
        ]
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
        offenders = []
        for path in task_files():
            if path == MAIN:
                continue
            for task in walk(load(path)):
                unknown = set(as_list(task.get("tags"))) - MAIN_TAGS
                if unknown:
                    offenders.append(
                        "{}: {} uses {}".format(
                            path.relative_to(ROOT),
                            task.get("name"),
                            sorted(unknown),
                        )
                    )
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
