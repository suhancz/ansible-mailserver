"""Tests that the LDAP client is configured before users and groups are made.

The users and groups of the role live in LDAP, so SSSD, nsswitch.conf and PAM
must be set up before the first user or group is created, and no local user or
group may be created before that. The tests follow the imports and includes of
tasks/main.yml in the order in which Ansible runs them (a path with a
template in it is not followed); nothing runs. PyYAML is needed.
"""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
BLOCK_KEYS = ("block", "rescue", "always")
FOLLOW_KEYS = (
    "ansible.builtin.import_tasks",
    "import_tasks",
    "ansible.builtin.include_tasks",
    "include_tasks",
)
LOCAL_ACCOUNT_KEYS = ("ansible.builtin.user", "ansible.builtin.group", "user", "group")
LDAP_CLIENT_TASKS = (
    "Configure sssd",
    "Configure nsswitch.conf",
    "Configure /etc/pam.d/system-auth",
)
LDAP_ACCOUNT_FILES = (
    "kolab/add_kolab_user.yml",
    "kolab/kolab_auth.yml",
    "ldap/add_admin_user_to_ldap_groups.yml",
    "ldap/wheel.yml",
    "ldap/ftp_group.yml",
    "ldap/dyndns_account.yml",
    "ldap/userhost_account.yml",
)


def followed_file(task):
    """Return the file that an import or include names, or None."""
    for key in FOLLOW_KEYS:
        if key in task:
            value = task[key]
            if isinstance(value, dict):
                value = value.get("file")
            if isinstance(value, str) and "{{" not in value:
                return value
    return None


def walk(relative):
    """Yield (file, task) for the tasks of a file in order, imports expanded."""
    path = TASKS / relative
    if not path.is_file():
        return
    yield from walk_list(relative, yaml.safe_load(path.read_text(encoding="utf-8")))


def walk_list(relative, tasks):
    """Yield (file, task) for a list of tasks, blocks and imports expanded."""
    for task in tasks or []:
        followed = followed_file(task)
        if followed:
            yield from walk(followed)
            continue
        for key in BLOCK_KEYS:
            if key in task:
                yield from walk_list(relative, task[key])
        if not any(key in task for key in BLOCK_KEYS):
            yield relative, task


def first_index(flat, predicate):
    """Return the index of the first task for which the predicate is true."""
    for index, (relative, task) in enumerate(flat):
        if predicate(relative, task):
            return index
    return None


class LdapFirstTest(unittest.TestCase):
    """The order of the LDAP client set-up and of the account tasks."""

    @classmethod
    def setUpClass(cls):
        """Read the tasks of the role in the order in which they run."""
        cls.flat = list(walk("main.yml"))
        cls.sssd = first_index(
            cls.flat,
            lambda relative, task: relative == "ldap/main.yml"
            and task.get("name") == "Configure sssd",
        )

    def test_the_order_is_found(self):
        """The tasks of the role were read through the imports."""
        self.assertGreater(len(self.flat), 300)
        self.assertIsNotNone(self.sssd)

    def test_no_local_user_or_group_before_the_ldap_client(self):
        """No user or group module runs before SSSD is configured."""
        early = [
            f"{relative}: {task.get('name')}"
            for relative, task in self.flat[: self.sssd]
            if any(key in task for key in LOCAL_ACCOUNT_KEYS)
        ]
        self.assertEqual([], early)

    def test_the_ldap_accounts_come_after_the_ldap_client(self):
        """The files that add users and groups to LDAP run after the client set-up."""
        early = [
            relative
            for relative, _ in self.flat[: self.sssd]
            if relative in LDAP_ACCOUNT_FILES
        ]
        self.assertEqual([], early)
        for relative in LDAP_ACCOUNT_FILES:
            self.assertIn(relative, [name for name, _ in self.flat], relative)

    def test_nsswitch_and_pam_come_before_the_ldap_accounts(self):
        """nsswitch.conf and PAM are changed before the first account is added."""
        first_account = first_index(
            self.flat, lambda relative, _: relative in LDAP_ACCOUNT_FILES
        )
        self.assertIsNotNone(first_account)
        for name in LDAP_CLIENT_TASKS:
            index = first_index(
                self.flat,
                lambda relative, task, name=name: relative == "ldap/main.yml"
                and task.get("name") == name,
            )
            self.assertIsNotNone(index, name)
            self.assertLess(index, first_account, name)


if __name__ == "__main__":
    unittest.main()
