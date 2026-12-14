"""Tests of files/ldap/numbers_lock.sh, the lock of the number allocation."""

import os
import pathlib
import subprocess
import tempfile
import time
import unittest

SCRIPT = (
    pathlib.Path(__file__).resolve().parents[1] / "files" / "ldap" / "numbers_lock.sh"
)


class NumbersLockTest(unittest.TestCase):
    """The script takes and releases a lock directory."""

    def setUp(self):
        """Use a lock path in a temporary directory."""
        # The cleanup removes the directory, so no with block
        # pylint: disable-next=consider-using-with
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.lock = pathlib.Path(self.directory.name) / "numbers.lock"

    def run_script(self, *arguments):
        """Run the script and return its exit code."""
        environment = dict(os.environ, NUMBERS_LOCK=str(self.lock))
        result = subprocess.run(
            ["bash", str(SCRIPT), *arguments],
            env=environment,
            check=False,
            capture_output=True,
        )
        return result.returncode

    def test_the_first_run_takes_the_lock_and_the_second_waits(self):
        """A lock that is held is not given to a second run."""
        self.assertEqual(0, self.run_script("take"))
        self.assertTrue(self.lock.is_dir())
        self.assertEqual(1, self.run_script("take"))

    def test_a_released_lock_can_be_taken_again(self):
        """The release removes the lock directory."""
        self.assertEqual(0, self.run_script("take"))
        self.assertEqual(0, self.run_script("release"))
        self.assertFalse(self.lock.exists())
        self.assertEqual(0, self.run_script("take"))

    def test_a_release_without_a_lock_is_no_error(self):
        """The release also runs after a run that never took the lock."""
        self.assertEqual(0, self.run_script("release"))

    def test_a_lock_of_ten_minutes_is_taken_over(self):
        """A lock that a dead run left is replaced by a new one."""
        self.lock.mkdir()
        old = time.time() - 600
        os.utime(self.lock, (old, old))
        self.assertEqual(0, self.run_script("take"))
        self.assertGreater(self.lock.stat().st_mtime, old + 300)
        leftovers = [p for p in self.lock.parent.iterdir() if ".stale." in p.name]
        self.assertEqual([], leftovers)

    def test_a_lock_of_one_minute_is_not_taken_over(self):
        """A lock that may belong to a live run stays."""
        self.lock.mkdir()
        recent = time.time() - 60
        os.utime(self.lock, (recent, recent))
        self.assertEqual(1, self.run_script("take"))
        self.assertLess(self.lock.stat().st_mtime, recent + 5)

    def test_an_unknown_action_is_an_error(self):
        """Only take and release are known."""
        self.assertEqual(2, self.run_script(""))
        self.assertEqual(2, self.run_script("break"))


if __name__ == "__main__":
    unittest.main()
