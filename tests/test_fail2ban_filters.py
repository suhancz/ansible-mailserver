"""Tests of the fail2ban filters of the role.

fail2ban stops the whole service, with every jail, when the failregex of one
filter has no group that names the address to ban: "No failure-id group in
..." (full build 50570971964 of feature/release-2.8, filter postfixadmin).
`fail2ban-client -t` does not find it, so the files are checked here:

- every filter file in files/fail2ban/ has a failregex;
- every line of a failregex has a failure-id group (<HOST>, <ADDR>, <F-ID>, or
  a named group host, ip4, ip6, dns or id);
- every line compiles as a Python regular expression once the tags of
  fail2ban are replaced;
- the files that the task tasks/fail2ban.yml copies are the files of the
  folder (only where that task exists);
- the sample lines of PostfixAdmin match its filter and give the address (only
  where that filter exists).

The tests read the files; fail2ban does not run. Run: python3 -m unittest
discover -s tests -v (PyYAML is needed).
"""

import configparser
import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILTER_DIR = ROOT / "files" / "fail2ban"
FILTER_TASKS = ROOT / "tasks" / "fail2ban.yml"
POSTFIXADMIN_FILTER = FILTER_DIR / "postfixadmin.conf"

ID_TAGS = ("<HOST>", "<ADDR>", "<F-ID>", "<F-ID ")
ID_GROUPS = ("(?P<host>", "(?P<ip4>", "(?P<ip6>", "(?P<dns>", "(?P<id>")


def filter_files():
    """The filter files of the role, sorted by name."""
    return sorted(FILTER_DIR.glob("*.conf"))


def failregex_lines(path):
    """The lines of the failregex option of a filter file."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read(path, encoding="utf-8")
    value = parser.get("Definition", "failregex", fallback="")
    return [line.strip() for line in value.splitlines() if line.strip()]


def as_python(line):
    """The line with the tags of fail2ban replaced by Python groups."""
    line = line.replace("<HOST>", r"(?P<host>\S+)")
    line = line.replace("<ADDR>", r"(?P<host>\S+)")
    line = re.sub(r"<F-[A-Z0-9_-]+(?: [^>]*)?>", "(", line)
    line = re.sub(r"</F-[A-Z0-9_-]+>", ")", line)
    line = re.sub(r"<(?!HOST>|ADDR>)[A-Z][A-Z0-9_-]*>", r"\\S+", line)
    return line


def has_failure_id(line):
    """True if the line names the address (or the id) to ban."""
    return any(tag in line for tag in ID_TAGS + ID_GROUPS)


class FilterFilesTest(unittest.TestCase):
    """What every filter file must have."""

    def test_there_are_filter_files(self):
        """The checks below are not empty by accident."""
        self.assertTrue(filter_files())

    def test_every_filter_has_a_failregex(self):
        """A filter without a failregex never bans anything."""
        for path in filter_files():
            with self.subTest(filter=path.name):
                self.assertTrue(failregex_lines(path))

    def test_every_failregex_line_has_a_failure_id(self):
        """Without <HOST> or <F-ID> fail2ban stops with all jails."""
        for path in filter_files():
            for line in failregex_lines(path):
                with self.subTest(filter=path.name, line=line):
                    self.assertTrue(has_failure_id(line), line)

    def test_every_failregex_line_compiles(self):
        """Every line is a valid regular expression once the tags are replaced."""
        for path in filter_files():
            for line in failregex_lines(path):
                with self.subTest(filter=path.name, line=line):
                    re.compile(as_python(line))


@unittest.skipUnless(FILTER_TASKS.exists(), "no tasks/fail2ban.yml here")
class FilterTaskTest(unittest.TestCase):
    """The task that copies the filters."""

    def test_the_task_copies_the_files_of_the_folder(self):
        """The loop of the copy task lists exactly the filter files."""
        tasks = yaml.safe_load(FILTER_TASKS.read_text(encoding="utf-8"))
        copy = next(
            task for task in tasks if task["name"] == "Create custom fail2ban filters"
        )
        self.assertEqual(sorted(copy["loop"]), [p.name for p in filter_files()])


@unittest.skipUnless(POSTFIXADMIN_FILTER.exists(), "no PostfixAdmin filter here")
class PostfixAdminFilterTest(unittest.TestCase):
    """The filter of the login failures of PostfixAdmin."""

    SAMPLES = {
        "PostfixAdmin user login failed (username: bob, ip_address: 192.0.2.7)": "192.0.2.7",
        "PostfixAdmin admin login failed (username: root, ip_address: 203.0.113.9)": "203.0.113.9",
    }

    def test_the_sample_lines_match_and_give_the_address(self):
        """Each sample line matches a failregex line and yields its address."""
        lines = [as_python(line) for line in failregex_lines(POSTFIXADMIN_FILTER)]
        for sample, address in self.SAMPLES.items():
            with self.subTest(sample=sample):
                found = [m for m in (re.search(p, sample) for p in lines) if m]
                self.assertTrue(found)
                self.assertEqual(found[0].group("host"), address)


if __name__ == "__main__":
    unittest.main()
