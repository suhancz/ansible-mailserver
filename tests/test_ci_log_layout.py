"""Tests for tests/ci_log_layout.sh, the folders of the ci-results branch."""

import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("ci_log_layout.sh")

MOVES = {
    "test-users.log": "unit/users.log",
    "test-unit.log": "unit/unit.log",
    "test-backups-functional.log": "systemd/backups-functional.log",
    "test-backup-before-deploy.log": "systemd/backup-before-deploy.log",
    "test-backup-restore-ldap.log": "systemd/backup-restore-ldap.log",
    "test-backup-restore-vsftpd.log": "systemd/backup-restore-vsftpd.log",
    "test-restore-after-deploy.log": "systemd/restore-after-deploy.log",
    "test-backup-templates.log": "systemd/backup-templates.log",
    "test-container.log": "container/container.log",
    "test-container-certificate-reload.log": "container/certificate-reload.log",
    "test-acme.log": "container/acme.log",
    "probe-upgrade_baseline.log": "probes/upgrade_baseline.log",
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

    def test_empty_directory_passes(self):
        """A directory without logs is not an error."""
        with tempfile.TemporaryDirectory() as tmp:
            self.layout(tmp)


if __name__ == "__main__":
    unittest.main()
