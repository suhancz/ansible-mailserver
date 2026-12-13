"""Tests that the dynamic includes with tags apply them to the included tasks.

The tags of an include_tasks reach only the include itself. A task of the
included file runs with --tags only if it has the tag too, and apply: tags:
gives it the tag. The includes of tasks/main.yml are tested in
tests/test_task_tags.py; these are the includes of tasks/dns/dyndns.yml, which
have the tag users besides dyndns and poweradmin.

The tests read the files; nothing runs. PyYAML is needed.
"""

import unittest

import test_task_tags as role_tags

DYNDNS = role_tags.TASKS / "dns" / "dyndns.yml"


class DynDnsIncludeTagsTest(unittest.TestCase):
    """Checks of the tags of the includes in tasks/dns/dyndns.yml."""

    def includes(self):
        """The include tasks of the DynDNS task file."""
        return [
            task
            for task in role_tags.load(DYNDNS)
            if role_tags.include_arguments(task) is not None
        ]

    def test_the_includes_are_the_known_ones(self):
        """The file has exactly the three known includes."""
        self.assertEqual(
            [
                ("Add generic DynDNS A records", "dns/add_dns_record.yml"),
                ("Add generic DynDNS AAAA records", "dns/add_dns_record.yml"),
                (
                    "Configure DynDNS subdomains",
                    "dns/configure_dyndns_subdomain.yml",
                ),
            ],
            [
                (task.get("name"), role_tags.included_file(task))
                for task in self.includes()
            ],
        )

    def test_every_include_applies_its_tags(self):
        """Each include applies the same tags to the tasks it includes."""
        for task in self.includes():
            with self.subTest(include=task.get("name")):
                arguments = role_tags.include_arguments(task)
                self.assertIsInstance(arguments, dict)
                applied = arguments.get("apply", {}).get("tags")
                self.assertTrue(task.get("tags"))
                self.assertEqual(
                    sorted(role_tags.as_list(task["tags"])),
                    sorted(role_tags.as_list(applied)),
                )

    def test_the_tag_users_reaches_the_included_tasks(self):
        """The tag users is among the tags applied to the included tasks."""
        for task in self.includes():
            with self.subTest(include=task.get("name")):
                applied = role_tags.include_arguments(task)["apply"]["tags"]
                self.assertIn("users", role_tags.as_list(applied))


if __name__ == "__main__":
    unittest.main()
