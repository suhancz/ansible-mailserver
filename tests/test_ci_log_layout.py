"""Tests for tests/ci_log_layout.sh, the folders of the ci-results branch."""

import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("ci_log_layout.sh")

MOVES = {
    "test-users.log": "unit/users.log",
    "test-unit.log": "unit/unit.log",
    "test-backups.log": "unit/backups.log",
    "test-wireguard-addresses.log": "unit/wireguard-addresses.log",
    "test-backups-functional.log": "systemd/backups-functional.log",
    "test-backup-before-deploy.log": "systemd/backup-before-deploy.log",
    "test-backup-restore-ldap.log": "systemd/backup-restore-ldap.log",
    "test-restore-after-deploy.log": "systemd/restore-after-deploy.log",
    "test-ssh-backups-functional.log": "systemd-ssh/backups-functional.log",
    "test-ssh-restore-after-deploy.log": "systemd-ssh/restore-after-deploy.log",
    "test-container.log": "container/container.log",
    "test-container-el9.log": "container-el9/container-el9.log",
    "test-acme.log": "acme/acme.log",
    "test-sssd.log": "sssd/sssd.log",
    "test-pdns-recursor.log": "pdns-recursor/pdns-recursor.log",
    "test-postfix-config.log": "postfix-config/postfix-config.log",
    "test-manticore-dropin.log": "manticore-dropin/manticore-dropin.log",
    "test-systemd-hardening.log": "systemd-hardening/systemd-hardening.log",
    "test-spamassassin-lint-rules.log": "spamassassin-lint/rules.log",
    "test-spamassassin-lint-sieve.log": "spamassassin-lint/sieve.log",
    "test-vpn-routing.log": "vpn/routing.log",
    "probe-summary.log": "probes/summary.log",
    "probe-kolab_fresh_install.log": "probes/kolab_fresh_install.log",
    "kolab-patches.log": "probes/kolab-patches.log",
}


class CiLogLayoutTest(unittest.TestCase):
    """Checks of the folders that ci_log_layout.sh sorts the logs into."""

    def layout(self, directory):
        """Run the script on a directory."""
        subprocess.run(["bash", str(SCRIPT), str(directory)], check=True)

    def test_every_log_moves_to_its_folder(self):
        """Each log lands in the folder of its test category."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in MOVES:
                (root / name).write_text(name)
            self.layout(root)
            found = sorted(str(path.relative_to(root)) for path in root.rglob("*.log"))
            self.assertEqual(found, sorted(MOVES.values()))
            for name, target in MOVES.items():
                self.assertEqual((root / target).read_text(), name)

    def test_lint_unknown_and_subfolders_stay(self):
        """lint.log, unknown names and files of subfolders do not move."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "lint").mkdir()
            for name in ("lint.log", "other.log", "lint/a.log"):
                (root / name).write_text(name)
            self.layout(root)
            found = sorted(str(path.relative_to(root)) for path in root.rglob("*.log"))
            self.assertEqual(found, ["lint.log", "lint/a.log", "other.log"])

    def test_the_diagnosis_of_a_log_goes_to_files_by_topic(self):
        """The lines of a topic move to <name>.<topic>.log, the rest stays."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "test-acme.log").write_text(
                "##### progress: 30 s\n"
                "##### acme-dns: a\n"
                "##### acme-boulder: b\n"
                "##### acme-dns: c\n"
            )
            self.layout(root)
            self.assertEqual(
                (root / "acme/acme.dns.log").read_text(),
                "##### acme-dns: a\n##### acme-dns: c\n",
            )
            self.assertEqual(
                (root / "acme/acme.boulder.log").read_text(),
                "##### acme-boulder: b\n",
            )
            main = (root / "acme/acme.log").read_text()
            self.assertIn("##### progress: 30 s", main)
            self.assertNotIn("acme-dns: a", main)
            self.assertIn("##### diagnosis: in acme.<topic>.log", main)

    def test_a_second_run_does_not_split_the_topic_files_again(self):
        """The files of the topics are not split into files of files."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "test-container.log").write_text("##### acme-host: a\n")
            self.layout(root)
            self.layout(root)
            found = sorted(str(path.relative_to(root)) for path in root.rglob("*.log"))
            self.assertEqual(
                found, ["container/container.host.log", "container/container.log"]
            )

    def test_empty_directory_passes(self):
        """A directory without logs is not an error."""
        with tempfile.TemporaryDirectory() as tmp:
            self.layout(tmp)


if __name__ == "__main__":
    unittest.main()
