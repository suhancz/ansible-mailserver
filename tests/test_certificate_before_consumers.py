"""Tests that the certificate exists before anything that serves or uses it.

tasks/security/ssl.yml issues the Let's Encrypt certificate. Every service
that serves it (Apache, Postfix, Cyrus IMAP, vsftpd, the directory server) or
reads it (the BindFS mounts, the renewal hook) must be set up after it, or the
service starts with a certificate file that does not exist.

For every import of tasks/main.yml the test collects the task files that it
loads (imports and includes with a fixed file name, to any depth) and the
templates and files that they copy by a fixed name, and looks for the paths of
the certificate in their text. An import that mentions the certificate has to
come after the import of security/ssl.yml. The backups only copy the
certificate directory and are exempt. The tests read the files; nothing runs.
PyYAML is needed.
"""

import re
import unittest

import test_all_dynamic_includes as includes
import test_task_tags as role_tags

SSL = "security/ssl.yml"
NEEDLES = (
    "/etc/letsencrypt",
    "letsencrypt/certificates",
    "/usr/local/sbin/certificate-reload",
)
EXEMPT_PREFIXES = ("backups/",)
SOURCE = re.compile(r"^\s*(?:-\s*)?src:\s*[\"']?([^\"'\s{]+)", re.MULTILINE)


def resolve(name, parent=None):
    """The path of a task file by its name, or None if there is no such file."""
    candidates = [role_tags.TASKS / name]
    if parent is not None:
        candidates.append(parent.parent / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def closure(name, seen=None):
    """The task files that a task file loads, itself included."""
    seen = {} if seen is None else seen
    path = resolve(name)
    if path is None or name in seen:
        return seen
    seen[name] = path
    for task in role_tags.walk(role_tags.load(path)):
        destination = includes.target(task)
        if destination is not None:
            closure(destination, seen)
    return seen


def text_of(name):
    """The text of an import: its task files and the sources they copy."""
    parts = []
    for path in closure(name).values():
        text = path.read_text(encoding="utf-8")
        parts.append(text)
        for source in SOURCE.findall(text):
            for directory in ("templates", "files"):
                candidate = role_tags.ROOT / directory / source
                if candidate.is_file():
                    parts.append(candidate.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(parts)


def main_imports():
    """The file names that tasks/main.yml imports, in order."""
    names = []
    for task in role_tags.load(role_tags.MAIN):
        name = role_tags.included_file(task)
        if isinstance(name, str):
            names.append(name)
    return names


def uses_certificate(name):
    """Whether an import mentions the paths of the certificate."""
    text = text_of(name)
    return any(needle in text for needle in NEEDLES)


class CertificateBeforeConsumersTest(unittest.TestCase):
    """Checks of the order of the imports of tasks/main.yml."""

    def test_ssl_is_imported_by_main(self):
        """The certificate task file is imported exactly once."""
        self.assertEqual(1, main_imports().count(SSL))

    def test_known_consumers_are_found(self):
        """The search finds the services that are known to use the certificate."""
        consumers = {name for name in main_imports() if uses_certificate(name)}
        for name in (
            "kolab/main.yml",
            "misc/ftp.yml",
            "httpd/main.yml",
            "mail/postfix.yml",
        ):
            with self.subTest(file=name):
                self.assertIn(name, consumers)

    def test_nothing_before_ssl_uses_the_certificate(self):
        """No import before the certificate task file mentions the certificate."""
        names = main_imports()
        before = names[: names.index(SSL)]
        offenders = [
            name
            for name in before
            if not name.startswith(EXEMPT_PREFIXES) and uses_certificate(name)
        ]
        self.assertEqual([], offenders)

    def test_the_directory_server_gets_the_certificate_before_its_clients(self):
        """The LDAP tasks install the certificate before the tasks that need it."""
        text = (role_tags.TASKS / "ldap/main.yml").read_text(encoding="utf-8")
        certificate = text.index("ldap/certificate.yml")
        for later in (
            "ldap/schema.yml",
            "ldap/tls_clients.yml",
            "ldap/sudo_ssh.yml",
            "ldap/postfix.yml",
            "name: Configure sssd",
        ):
            with self.subTest(later=later):
                self.assertLess(certificate, text.index(later))


if __name__ == "__main__":
    unittest.main()
