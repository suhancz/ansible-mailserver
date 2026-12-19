"""Tests of the wait for the DKIM record in tasks/propagate_dkim_txt_records.yml.

The task community.dns.wait_for_txt waits until the record is visible through
the public delegation of the domain. A container has no delegation for its
test zone, and the module retries for much longer than the deployment may take: the full build of
feature/release-2.8 sat 48 minutes on this task and ran into the limit of 60
minutes. The task is skipped when mailserver_container is true. The tests read
the file; nothing runs. PyYAML is needed.
"""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "tasks" / "propagate_dkim_txt_records.yml"
MODULE = "community.dns.wait_for_txt"


def walk(tasks):
    """Yield every task of a list, blocks included."""
    for task in tasks or []:
        yield task
        for key in ("block", "rescue", "always"):
            yield from walk(task.get(key))


def wait_tasks():
    """The tasks that call the wait module."""
    tasks = yaml.safe_load(FILE.read_text(encoding="utf-8"))
    return [task for task in walk(tasks) if MODULE in task]


class DkimWaitTest(unittest.TestCase):
    """The wait is skipped in a container and stays in place elsewhere."""

    def test_there_is_one_wait(self):
        """The file has the wait task once."""
        self.assertEqual(1, len(wait_tasks()))

    def test_the_wait_is_skipped_in_a_container(self):
        """The condition of the task names mailserver_container."""
        condition = str(wait_tasks()[0].get("when", ""))
        self.assertIn("mailserver_container", condition)
        self.assertIn("not", condition)

    def test_the_wait_keeps_its_search_settings(self):
        """A real server still waits for the exact value of the record."""
        task = wait_tasks()[0]
        self.assertIn("desired_dkim_record != current_dkim_record", task["when"])
        record = task[MODULE]["records"][0]
        self.assertEqual("equals", record["mode"])
        self.assertIn("desired_dkim_record", record["values"])


if __name__ == "__main__":
    unittest.main()
