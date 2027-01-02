"""Tests of the Apache includes of the vhosts in templates/httpd.

The vhosts name the shared parts with the Include of Apache, not with the
include of Jinja: tasks/httpd_snippets.yml writes each part to a file of its
own, and tests/render_templates.py renders the files from that task file.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTTPD = ROOT / "templates" / "httpd"
sys.path.insert(0, str(Path(__file__).resolve().parent))

import render_templates as rt  # noqa: E402  # pylint: disable=wrong-import-position

SSL_LINES = (
    "SSLCertificateFile /etc/letsencrypt/certificates/example.test.pem\n"
    "SSLCertificateKeyFile /etc/letsencrypt/certificates/example.test.key\n"
    "Include /etc/letsencrypt/options-ssl-apache.conf\n"
    'Header always set Strict-Transport-Security "max-age=31536000"\n'
    "SSLUseStapling on\n"
)
SNIPPETS = "/etc/httpd/snippets/"


def render(name: str) -> str:
    """Render a template of templates/httpd."""
    return rt.render("httpd/" + name)


class ApacheIncludeTest(unittest.TestCase):
    """The templates use Apache includes and no Jinja include."""

    def test_no_template_uses_a_jinja_include(self) -> None:
        """A shared part is a file for Apache, not a copy made by Jinja."""
        for path in sorted(rt.TEMPLATES.rglob("*.j2")):
            with self.subTest(template=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"\{%-?\s*(include|import|extends)")

    def test_every_included_file_is_written_by_a_task(self) -> None:
        """Each Include of a vhost names a file that the role writes."""
        variables = rt.context()
        written = set(rt.snippets(variables)) | {
            variables["httpd_access_admin_file"],
            variables["httpd_access_all_file"],
            variables["dyndns_forward_dns_file"],
            variables["dyndns_forward_dns_all_file"],
            SNIPPETS + "dns-over-https.inc",
            "/etc/letsencrypt/options-ssl-apache.conf",
        }
        for path in sorted(HTTPD.glob("*.conf.j2")):
            with self.subTest(vhost=path.name):
                text = render(path.name)
                found = re.findall(r"^\s*Include(?:Optional)?\s+(\S+)", text, re.M)
                self.assertTrue(set(found) <= written, set(found) - written)


class SslIncludeTest(unittest.TestCase):
    """The certificate lines of the HTTPS vhosts are one file."""

    VHOSTS = (
        "clientip",
        "cyrus",
        "domain",
        "dyndns",
        "kolab",
        "postfixadmin",
        "poweradmin",
        "userhosts",
        "vpn",
        "webdav",
        "wildcard",
    )
    FILE = SNIPPETS + "ssl-certificate.inc"

    def test_the_file_has_the_five_lines(self) -> None:
        """The task writes the certificate lines of the vhosts."""
        self.assertEqual(rt.snippets()[self.FILE], SSL_LINES)

    def test_every_vhost_includes_the_file_and_has_no_lines_of_its_own(self) -> None:
        """The vhosts name the file once and hold none of the lines."""
        for vhost in self.VHOSTS:
            with self.subTest(vhost=vhost):
                source = (HTTPD / f"{vhost}-le-ssl.conf.j2").read_text("utf-8")
                self.assertIn("Include {{ httpd_ssl_certificate_file }}\n", source)
                self.assertNotIn("SSLCertificateFile", source)
                text = render(f"{vhost}-le-ssl.conf.j2")
                self.assertEqual(text.count("Include " + self.FILE + "\n"), 1)

    def test_the_doh_include_stays_in_every_vhost(self) -> None:
        """The DNS over HTTPS snippet is still named in each HTTPS vhost."""
        for path in sorted(HTTPD.glob("*-le-ssl.conf.j2")):
            with self.subTest(vhost=path.name):
                self.assertIn(
                    "IncludeOptional /etc/httpd/snippets/dns-over-https.inc",
                    render(path.name),
                )


class PoweradminDocrootTest(unittest.TestCase):
    """clientip has the document root of PowerAdmin, as an include."""

    FILE = SNIPPETS + "poweradmin-docroot.inc"

    def test_the_file_has_the_root_the_logs_and_the_directories(self) -> None:
        """The root, the logs and the two Directory blocks are in the file."""
        text = rt.snippets()[self.FILE]
        self.assertIn("  DocumentRoot /var/www/poweradmin/\n", text)
        self.assertIn("CustomLog /var/log/httpd/poweradmin_access.log combined", text)
        self.assertEqual(text.count("<Directory"), 2)

    def test_both_vhosts_include_it(self) -> None:
        """The vhosts have the include and no root of their own."""
        for vhost in ("clientip",):
            with self.subTest(vhost=vhost):
                text = render(f"{vhost}-le-ssl.conf.j2")
                self.assertIn("Include " + self.FILE + "\n", text)
                self.assertNotIn("DocumentRoot", text)
                self.assertIn(f"ServerName {vhost}.example.test", text)


class RedirectIncludeTest(unittest.TestCase):
    """Each port 80 vhost keeps its names inline and shares one redirect tail."""

    NAMES = {
        "domain": [
            "mail.example.test",
            "example.test",
            "one.test",
            "two.test",
            "mail.vpn.example.test",
        ],
        "webdav": [
            "webdav.example.test",
            "webdav.one.test",
            "webdav.two.test",
            "webdav.vpn.example.test",
        ],
        "clientip": ["clientip.example.test"],
        "cyrus": ["cyrus.example.test"],
        "dyndns": ["dyndns.example.test"],
        "kolab": [
            "kolab.example.test",
            "kolab.one.test",
            "kolab.two.test",
            "autodiscover.example.test",
            "autodiscover.one.test",
            "autodiscover.two.test",
            "kolab.vpn.example.test",
            "autodiscover.vpn.example.test",
        ],
        "postfixadmin": ["postfixadmin.vpn.example.test"],
        "poweradmin": ["poweradmin.vpn.example.test"],
        "vpn": ["vpn.example.test"],
        "wildcard": [],
    }

    def test_each_name_has_a_condition_and_the_last_has_no_or(self) -> None:
        """The conditions are joined with [OR] and end before the rule."""
        snippet = rt.snippets()[SNIPPETS + "redirect.inc"]
        for vhost, names in self.NAMES.items():
            with self.subTest(vhost=vhost):
                text = render(f"{vhost}.conf.j2")
                found = re.findall(r"RewriteCond %\{SERVER_NAME\} =(\S+)", text)
                self.assertEqual(found, names)
                self.assertEqual(
                    len(re.findall(r"\[OR\]", text)), max(0, len(names) - 1)
                )
                self.assertIn(
                    "RewriteCond %{REMOTE_ADDR} !^(127\\.[0-9.]+|::1)$",
                    snippet,
                )
                self.assertIn(
                    "RewriteRule ^ https://%{SERVER_NAME}%{REQUEST_URI} "
                    "[END,NE,R=permanent]\n",
                    snippet,
                )
                if names:
                    self.assertRegex(
                        text,
                        r"=" + re.escape(names[-1]) + r"(?: \[OR\])?\n"
                        r"\s*Include /etc/httpd/snippets/redirect\.inc",
                    )

    def test_redirects_do_not_use_generated_include_files(self) -> None:
        """One common Apache file is rendered, not one file per vhost."""
        files = rt.snippets()
        self.assertIn(SNIPPETS + "redirect.inc", files)
        self.assertFalse(any("/redirect-" in path for path in files))
        for vhost in self.NAMES:
            with self.subTest(vhost=vhost):
                text = render(f"{vhost}.conf.j2")
                self.assertEqual(text.count("Include " + SNIPPETS + "redirect.inc"), 1)

    def test_the_domain_vhost_still_checks_that_the_request_is_plain(self) -> None:
        """The HTTPS condition precedes domain-specific name conditions."""
        text = render("domain.conf.j2")
        self.assertIn("RewriteEngine on", text)
        self.assertIn("RewriteCond %{HTTPS} off", text)
        self.assertLess(
            text.index("RewriteCond %{HTTPS} off"),
            text.index("RewriteCond %{SERVER_NAME} =mail.example.test"),
        )
        self.assertLess(
            text.index("RewriteCond %{SERVER_NAME} =mail.example.test"),
            text.index("Include " + SNIPPETS + "redirect.inc"),
        )


class NoRepeatedBlocksTest(unittest.TestCase):
    """No unintended block of lines stands twice in the HTTPD templates."""

    BLOCK = 5
    TOKENS = 50
    INLINE_REDIRECT_LOOP = (
        "{% for redirect_name in redirect_names %}",
        "RewriteCond %{SERVER_NAME} ={{ redirect_name }}{{ ' [OR]' if not loop.last else '' }}",
        "{% endfor %}",
        "Include {{ httpd_redirect_file }}",
        "{% endif %}",
    )
    maxDiff = None

    @staticmethod
    def lines(path: Path) -> list[tuple[int, str]]:
        """The numbered lines of a file, without blanks and indentation."""
        text = path.read_text(encoding="utf-8")
        return [
            (number, line.strip())
            for number, line in enumerate(text.splitlines(), 1)
            if line.strip()
        ]

    def repeated(self, paths: list[Path]) -> list[str]:
        """Where a block of BLOCK lines occurs more than once."""
        seen: dict[tuple[str, ...], list[str]] = {}
        for path in paths:
            lines = self.lines(path)
            for start in range(len(lines) - self.BLOCK + 1):
                window = lines[start : start + self.BLOCK]
                key = tuple(text for _, text in window)
                if key == self.INLINE_REDIRECT_LOOP:
                    continue
                if len(re.findall(r"\w+|[^\w\s]", " ".join(key))) < self.TOKENS:
                    continue
                seen.setdefault(key, []).append(f"{path.name}:{window[0][0]}")
        return [" and ".join(places) for places in seen.values() if len(places) > 1]

    def test_the_templates_repeat_no_block(self) -> None:
        """No other large block is duplicated across the templates."""
        self.assertEqual(self.repeated(sorted(HTTPD.glob("*.j2"))), [])

    def test_the_check_finds_a_repeated_block(self) -> None:
        """The check is not empty by accident: two copies are reported."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        copies = []
        for name in ("a.j2", "b.j2"):
            copies.append(folder / name)
            copies[-1].write_text("# own line\n" + SSL_LINES, encoding="utf-8")
        self.assertEqual(
            self.repeated(copies), ["a.j2:1 and b.j2:1", "a.j2:2 and b.j2:2"]
        )


class HttpdRenderJobTest(unittest.TestCase):
    """The CI job renders the templates and runs httpd -t on them."""

    SCRIPT = ROOT / "tests" / "httpd_render_container.sh"
    WORKFLOW = ROOT / ".github" / "workflows" / "tests.yml"

    def test_the_script_is_valid_bash(self) -> None:
        """bash -n reads it without running it."""
        result = subprocess.run(
            ["bash", "-n", str(self.SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_script_runs_the_command_of_dyndns_sync(self) -> None:
        """The same httpd -t as dyndns-sync, and broken files as controls."""
        script = self.SCRIPT.read_text(encoding="utf-8")
        sync = (ROOT / "templates/dyndns/dyndns-sync.sh.j2").read_text("utf-8")
        self.assertIn("httpd -t", sync)
        self.assertRegex(script, r"(?m)^httpd -t$")
        self.assertIn("NoSuchDirective", script)
        self.assertIn("httpd -t accepted a broken file", script)
        self.assertIn("httpd -t accepted vhosts without their include", script)

    def test_the_script_renders_every_vhost_and_include(self) -> None:
        """All vhosts by glob, the includes of the role and the access files."""
        script = self.SCRIPT.read_text(encoding="utf-8")
        self.assertIn('.glob("*.conf.j2")', script)
        self.assertIn("rt.snippets(context)", script)
        for include in ("access.inc.j2", "dns-over-https.inc.j2"):
            with self.subTest(include=include):
                self.assertIn(include, script)
                self.assertTrue((HTTPD / include).is_file())

    def test_the_job_runs_the_script_and_is_in_the_report(self) -> None:
        """The job calls the script, and the report waits for its result."""
        text = self.WORKFLOW.read_text(encoding="utf-8")
        job = text.split("  httpd-render:")[1].split("\n  report:")[0]
        self.assertIn("script: tests/httpd_render_container.sh", job)
        self.assertIn("name: httpd-render", job)
        report = text.split("\n  report:")[1]
        self.assertIn("      - httpd-render\n", report)
        self.assertIn("needs.httpd-render.result == 'success'", report)


if __name__ == "__main__":
    unittest.main()
