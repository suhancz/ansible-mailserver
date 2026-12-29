"""Tests of the include files of the Apache templates, rendered with Jinja."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import jinja2

HTTPD = Path(__file__).resolve().parent.parent / "templates" / "httpd"
VARS = {
    "mailserver_domain": "example.test",
    "mailserver_hostname": "mail",
    "custom_domains": ["one.test", "two.test"],
    "httpd_access_admin_file": "/etc/httpd/snippets/access-admin.inc",
    "httpd_access_all_file": "/etc/httpd/snippets/access-all.inc",
}
SSL_LINES = (
    "SSLCertificateFile /etc/letsencrypt/certificates/example.test.pem\n"
    "SSLCertificateKeyFile /etc/letsencrypt/certificates/example.test.key\n"
    "Include /etc/letsencrypt/options-ssl-apache.conf\n"
    'Header always set Strict-Transport-Security "max-age=31536000"\n'
    "SSLUseStapling on\n"
)


def render(name: str) -> str:
    """Render a template of templates/httpd the way Ansible does."""
    environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(HTTPD)),
        keep_trailing_newline=True,
        trim_blocks=True,
    )
    environment.filters["regex_replace"] = lambda value, pattern, text: re.sub(
        pattern, text, value
    )
    return environment.get_template(name).render(**VARS)


class SslIncludeTest(unittest.TestCase):
    """The certificate lines of the HTTPS vhosts are one file."""

    VHOSTS = (
        "clientip",
        "domain",
        "dyndns",
        "horde",
        "postfixadmin",
        "poweradmin",
        "vpn",
        "webdav",
        "wildcard",
    )

    def test_every_vhost_has_the_certificate_lines_in_one_block(self) -> None:
        """The five lines come out as they stood in the templates."""
        for vhost in self.VHOSTS:
            with self.subTest(vhost=vhost):
                text = render(f"{vhost}-le-ssl.conf.j2")
                self.assertEqual(text.count("SSLCertificateFile"), 1)
                self.assertIn(SSL_LINES, text)

    def test_the_vhosts_do_not_repeat_the_lines(self) -> None:
        """The templates name the include and hold none of the lines."""
        for vhost in self.VHOSTS:
            with self.subTest(vhost=vhost):
                source = (HTTPD / f"{vhost}-le-ssl.conf.j2").read_text("utf-8")
                self.assertIn("{% include 'ssl-certificate.inc.j2' %}", source)
                self.assertNotIn("SSLCertificateFile", source)

    def test_the_doh_include_stays_in_every_vhost(self) -> None:
        """The DNS over HTTPS snippet is still named in each HTTPS vhost."""
        for path in sorted(HTTPD.glob("*-le-ssl.conf.j2")):
            with self.subTest(vhost=path.name):
                self.assertIn(
                    "IncludeOptional /etc/httpd/snippets/dns-over-https.inc",
                    render(path.name),
                )


class PoweradminDocrootTest(unittest.TestCase):
    """clientip and dyndns share the document root of PowerAdmin."""

    def test_both_vhosts_get_the_same_root_and_logs(self) -> None:
        """The root, the logs and the two Directory blocks are in both."""
        for vhost in ("clientip", "dyndns"):
            with self.subTest(vhost=vhost):
                text = render(f"{vhost}-le-ssl.conf.j2")
                self.assertIn("  DocumentRoot /var/www/poweradmin/\n", text)
                self.assertIn(
                    "CustomLog /var/log/httpd/poweradmin_access.log combined", text
                )
                self.assertEqual(text.count("<Directory"), 2)
                self.assertIn(f"ServerName {vhost}.example.test", text)


class RedirectIncludeTest(unittest.TestCase):
    """The port 80 vhosts send every name to HTTPS with one include."""

    NAMES = {
        "domain": ["mail.example.test", "example.test", "one.test", "two.test"],
        "webdav": ["webdav.example.test", "webdav.one.test", "webdav.two.test"],
        "horde": ["horde.example.test", "horde.one.test", "horde.two.test"],
    }

    def test_each_name_has_a_condition_and_the_last_has_no_or(self) -> None:
        """The conditions are joined with [OR] and end before the rule."""
        for vhost, names in self.NAMES.items():
            with self.subTest(vhost=vhost):
                text = render(f"{vhost}.conf.j2")
                found = re.findall(r"RewriteCond %\{SERVER_NAME\} =(\S+)", text)
                self.assertEqual(found, names)
                self.assertEqual(len(re.findall(r"\[OR\]", text)), len(names) - 1)
                self.assertRegex(
                    text,
                    r"=" + re.escape(names[-1]) + r"\n\s*RewriteRule \^ https://"
                    r"%\{SERVER_NAME\}%\{REQUEST_URI\} \[END,NE,R=permanent\]\n",
                )

    def test_the_domain_vhost_still_checks_that_the_request_is_plain(self) -> None:
        """Only the main vhost has the HTTPS condition and the engine switch."""
        text = render("domain.conf.j2")
        self.assertIn("RewriteEngine on", text)
        self.assertIn("RewriteCond %{HTTPS} off", text)


class NoRepeatedBlocksTest(unittest.TestCase):
    """No block of lines stands twice in the templates of templates/httpd."""

    BLOCK = 5
    TOKENS = 50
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
                if len(re.findall(r"\w+|[^\w\s]", " ".join(key))) < self.TOKENS:
                    continue
                seen.setdefault(key, []).append(f"{path.name}:{window[0][0]}")
        return [" and ".join(places) for places in seen.values() if len(places) > 1]

    def test_the_templates_repeat_no_block(self) -> None:
        """A repeated block belongs in an include file."""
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

    ROOT = HTTPD.parent.parent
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
        """The same httpd -t as dyndns-sync, and a broken file as control."""
        script = self.SCRIPT.read_text(encoding="utf-8")
        sync = (self.ROOT / "templates/dyndns/dyndns-sync.sh.j2").read_text("utf-8")
        self.assertIn("httpd -t", sync)
        self.assertRegex(script, r"(?m)^httpd -t$")
        self.assertIn("NoSuchDirective", script)
        self.assertIn("httpd -t accepted a broken file", script)

    def test_the_script_renders_every_template_and_include(self) -> None:
        """All vhosts by glob, and the access and DoH includes by name."""
        script = self.SCRIPT.read_text(encoding="utf-8")
        self.assertIn('HTTPD.glob("*.conf.j2")', script)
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
