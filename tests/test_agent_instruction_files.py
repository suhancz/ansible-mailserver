"""Tests of the files that point coding agents to AGENTS.md.

AGENTS.md is read by many coding agents, but not by all of them, and not by
default. The files below make the others read it too: CLAUDE.md for Claude
Code (it reads AGENTS.md only when no CLAUDE.md exists, so the file imports
it), .gemini/settings.json for Gemini CLI and .aider.conf.yml for Aider.
The tests read the files; nothing runs.
"""

import json
import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


class AgentInstructionFilesTest(unittest.TestCase):
    """Every agent that does not read AGENTS.md by default is pointed to it."""

    def test_agents_md_exists(self):
        """The file that the others point to."""
        self.assertTrue((ROOT / "AGENTS.md").is_file())

    def test_claude_md_imports_agents_md(self):
        """An import line of its own, which Claude Code resolves."""
        lines = (ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines()
        self.assertIn("@AGENTS.md", lines)

    def test_gemini_reads_agents_md(self):
        """The context file of Gemini CLI is AGENTS.md."""
        path = ROOT / ".gemini" / "settings.json"
        settings = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(settings["context"]["fileName"], "AGENTS.md")

    def test_aider_reads_agents_md(self):
        """Aider reads the file as read-only context."""
        path = ROOT / ".aider.conf.yml"
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(config["read"], "AGENTS.md")


if __name__ == "__main__":
    unittest.main()
