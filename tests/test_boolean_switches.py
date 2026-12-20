"""Tests that the switches of the role are read as booleans.

A switch can arrive as the string "yes" or "no" (the command line, an
inventory). A bare condition treats "no" as true and a comparison with "yes"
misses a real true. Every use of a switch in a task, a handler or a template
needs the bool filter. The tests read the files; nothing runs.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SWITCHES = (
    "public_dns",
    "reset",
    "production",
    "forgotten_mariadb_root_password",
    "mailserver_container",
    "wireguard_internet",
    "wireguard_print_qr_codes",
)
NAMES = "|".join(SWITCHES)
BOOL = r"(?!\s*\|\s*(?:default\([^)]*\)\s*\|\s*)?bool\b)"
USE = re.compile(
    r"(?:when:\s*|\bnot\s+|\band\s+|\bor\s+|\bif\s+|\(\s*|\{\{\s*)"
    rf"(?:{NAMES})\b(?!\s*[:=]){BOOL}"
)
COMPARISON = re.compile(rf"\b(?:{NAMES})\b\s*(?:==|!=)")
SOURCES = ("tasks/*.yml", "handlers/*.yml", "templates/**/*.j2")


def code_lines(path):
    """The lines of a file without comments."""
    text = path.read_text(encoding="utf-8")
    for number, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"\s#.*$", "", line)
        if line.strip() and not line.lstrip().startswith("#"):
            yield number, line


def all_findings(pattern):
    """The matches of the pattern in every source file of the role."""
    found = []
    for glob in SOURCES:
        for path in sorted(ROOT.glob(glob)):
            for number, line in code_lines(path):
                if pattern.search(line):
                    name = path.relative_to(ROOT)
                    found.append(f"{name}:{number}: {line.strip()}")
    return found


class BooleanSwitchTest(unittest.TestCase):
    """The switches go through the bool filter."""

    def test_no_switch_is_used_without_the_bool_filter(self):
        """A bare switch in a condition or an expression is a finding."""
        self.assertEqual([], all_findings(USE))

    def test_no_switch_is_compared_with_a_string(self):
        """A comparison of a switch with a value is a finding."""
        self.assertEqual([], all_findings(COMPARISON))

    def test_the_check_finds_a_bare_switch(self):
        """The pattern flags bare uses and accepts the filtered ones."""
        bare = [
            "  when: reset",
            "  when: not (production)",
            "x: {{ a if public_dns }}",
        ]
        good = [
            "  when: reset | bool",
            "  when: not (production | default(false) | bool)",
            "  name: dnf module reset php",
        ]
        for line in bare:
            self.assertTrue(USE.search(line), line)
        for line in good:
            self.assertFalse(USE.search(line), line)


if __name__ == "__main__":
    unittest.main()
