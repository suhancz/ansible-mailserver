"""Tests of the job that checks the syntax of the rendered templates.

The job runs tests/template_syntax_container.sh with php, bash, Python and an
INI parser. These tests render the same templates here and run the checkers
that are at hand, so that a template that no longer renders fails early.
"""

import configparser
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import render_templates as rt  # noqa: E402  # pylint: disable=wrong-import-position

SCRIPT = HERE / "template_syntax_container.sh"


def listed(name):
    """Return the entries of a bash array of the script."""
    text = SCRIPT.read_text(encoding="utf-8")
    match = re.search(name + r"=\(\s*(.*?)\s*\)\n", text, re.S)
    assert match, name
    return match.group(1).split()


class TemplateSyntaxTest(unittest.TestCase):
    """The templates of the job render and pass the checker of their language."""

    def render(self, name):
        """Render a template that the script lists."""
        return rt.render(name + ".j2")

    def test_the_script_is_valid_bash_and_covers_the_templates(self):
        """bash -n reads it, and every listed template exists."""
        done = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        names = (
            listed("php_files")
            + listed("shell_files")
            + listed("python_files")
            + listed("ini_files")
        )
        self.assertEqual(len(names), 8)
        for name in names:
            with self.subTest(template=name):
                self.assertTrue((rt.TEMPLATES / (name + ".j2")).is_file())

    def test_the_shell_templates_pass_bash_n(self):
        """The rendered shell scripts have no syntax error."""
        for name in listed("shell_files"):
            with self.subTest(template=name), tempfile.NamedTemporaryFile(
                "w", suffix=".sh"
            ) as handle:
                handle.write(self.render(name))
                handle.flush()
                done = subprocess.run(
                    ["bash", "-n", handle.name],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(done.returncode, 0, done.stderr)

    def test_the_python_template_compiles(self):
        """The rendered Python script has no syntax error."""
        for name in listed("python_files"):
            with self.subTest(template=name):
                compile(self.render(name), name, "exec")

    def test_the_ini_template_is_read_by_the_parser(self):
        """The rendered file for dscreate has sections and no duplicate key."""
        for name in listed("ini_files"):
            with self.subTest(template=name):
                parser = configparser.ConfigParser(interpolation=None)
                parser.read_string(self.render(name))
                self.assertTrue(parser.sections())

    def test_the_php_templates_render_without_template_text(self):
        """No Jinja text is left in a rendered PHP file (php -l runs in CI)."""
        for name in listed("php_files"):
            with self.subTest(template=name):
                text = self.render(name)
                self.assertNotIn("{{", text)
                self.assertNotIn("{%", text)
                self.assertTrue(text.lstrip().startswith("<?php"))

    def test_the_pdns_settings_are_key_value_lines(self):
        """One key=value line per setting, no repeated key, no Python booleans."""
        settings = rt.context()["pdns_settings"]
        for name in listed("pdns_files"):
            with self.subTest(template=name):
                text = self.render(name)
                self.assertNotIn("{{", text)
                keys = []
                for line in text.splitlines():
                    if not line.strip() or line.startswith("#"):
                        continue
                    self.assertRegex(line, r"^[a-z0-9-]+=.*$")
                    key, value = line.split("=", 1)
                    self.assertNotIn(value, ("True", "False", "None"), line)
                    keys.append(key)
                self.assertEqual(len(keys), len(settings))
                self.assertEqual(len(keys), len(set(keys)))

    def test_the_pdns_port_follows_the_variable(self):
        """local-port is pdns_port: 5300 by default, the override elsewhere."""
        name = "pdns/ansible-mailserver.conf.j2"
        self.assertIn("\nlocal-port=5300\n", "\n" + rt.render(name) + "\n")
        text = rt.render(name, rt.context(pdns_port=5400))
        self.assertIn("\nlocal-port=5400\n", "\n" + text + "\n")
        self.assertNotIn("5300", text)

    def test_dnsdist_asks_the_ports_of_the_variables(self):
        """The two backends of DNSDist are pdns_port and recursor_port."""
        name = "dnsdist/dnsdist.conf.j2"
        text = rt.render(name)
        self.assertIn("address='127.0.0.1:5300', pool='auth'", text)
        self.assertIn("address='127.0.0.1:5301', pool='recursor'", text)
        text = rt.render(name, rt.context(pdns_port=5400, recursor_port=5401))
        self.assertIn("address='127.0.0.1:5400', pool='auth'", text)
        self.assertIn("address='127.0.0.1:5401', pool='recursor'", text)
        self.assertNotIn("5300", text)
        self.assertNotIn("5301", text)

    def test_the_pdns_api_port_follows_the_variable(self):
        """webserver-port is pdns_api_port: 8081 by default, else the override."""
        name = "pdns/ansible-mailserver.conf.j2"
        self.assertIn("\nwebserver-port=8081\n", "\n" + rt.render(name) + "\n")
        text = rt.render(name, rt.context(pdns_api_port=8082))
        self.assertIn("\nwebserver-port=8082\n", "\n" + text + "\n")
        self.assertNotIn("8081", text)

    def test_lego_asks_the_api_on_the_port_of_the_variable(self):
        """PDNS_API_URL of lego follows pdns_api_port."""
        name = "systemd/lego.env.j2"
        self.assertIn('PDNS_API_URL="http://127.0.0.1:8081/"\n', rt.render(name))
        text = rt.render(name, rt.context(pdns_api_port=8082))
        self.assertIn('PDNS_API_URL="http://127.0.0.1:8082/"\n', text)
        self.assertNotIn("8081", text)

    def test_the_script_checks_the_pdns_file_with_pdns_server(self):
        """The container job reads the file with pdns_server and has a control."""
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(listed("pdns_files"), ["pdns/ansible-mailserver.conf"])
        self.assertIn("include-dir=", text)
        self.assertIn('check "pdns_server --config=check" pdns_server', text)
        self.assertIn('control "pdns_server --config=check" pdns_server', text)

    def test_the_job_runs_the_script_and_is_in_the_report(self):
        """The job calls the script, and the report waits for its result."""
        text = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        job = text.split("  template-syntax:")[1].split("\n  report:")[0]
        self.assertIn("script: tests/template_syntax_container.sh", job)
        report = text.split("\n  report:")[1]
        self.assertIn("      - template-syntax\n", report)
        self.assertIn("needs.template-syntax.result == 'success'", report)


if __name__ == "__main__":
    unittest.main()
