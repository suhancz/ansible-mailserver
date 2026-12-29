"""Tests of the include files of the Apache templates, rendered with Jinja."""

import re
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


if __name__ == "__main__":
    unittest.main()
