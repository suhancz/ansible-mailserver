"""Tests of the SpamAssassin rules and of the job that lints them.

The real check is the job spamassassin-rules of .github/workflows/tests-systemd.yml:
it writes the rules with the task of the role and runs spamassassin --lint.
The tests here keep that job tied to the role and the rules free of copies.
"""

import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(name):
    """Return the text of a file of the repository."""
    return (ROOT / name).read_text(encoding="utf-8")


class SpamassassinRulesTest(unittest.TestCase):
    """Tests of the files around spamassassin_rules."""

    def test_the_role_and_the_test_use_the_same_task_file(self):
        """The playbook of the job imports the file that the role imports."""
        role = read("tasks/mail/spamassassin.yml")
        play = read("tests/spamassassin_rules.yml")
        self.assertIn("import_tasks: spamassassin_rules.yml", role)
        self.assertIn("import_tasks: ../tasks/mail/spamassassin_rules.yml", play)
        self.assertNotIn("lineinfile", role.split("Configure SPAMAssassin rules")[1])
        self.assertIn(
            'loop: "{{ spamassassin_rules }}"',
            read("tasks/mail/spamassassin_rules.yml"),
        )

    def test_the_job_lints_with_spamassassin(self):
        """The matrix of the systemd job has the entry with SpamAssassin."""
        jobs = yaml.safe_load(read(".github/workflows/tests-systemd.yml"))["jobs"]
        entries = {
            e["name"]: e for e in jobs["systemd"]["strategy"]["matrix"]["include"]
        }
        entry = entries["spamassassin-rules"]
        self.assertEqual(entry["playbook"], "tests/spamassassin_rules.yml")
        self.assertIn("spamassassin", entry["prepare"])
        self.assertIn("spamassassin --lint", read("tests/spamassassin_rules.yml"))

    def test_the_rules_take_the_lists_from_the_variables(self):
        """The users and the domains are built once, not in every rule."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertIn("mail_users", defaults["spamassassin_mail_users_regex"])
        self.assertIn("domains", defaults["spamassassin_domains_regex"])
        text = read("defaults/main.yml")
        self.assertEqual(len(re.findall(r"set mail_users", text)), 2)
        self.assertEqual(len(re.findall(r"set domains = \[", text)), 1)
        values = {
            r["key"]: r["value"]
            for r in defaults["spamassassin_rules"]
            if r["type"] in ("body", "header")
        }
        for key in ("SUBJECT_SPAM", "__DOMAIN_IN_TO", "BE_POLITE"):
            self.assertIn("spamassassin_domains_regex", values[key])


if __name__ == "__main__":
    unittest.main()
