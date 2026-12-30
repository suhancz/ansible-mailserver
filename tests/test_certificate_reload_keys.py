"""Tests of drop_stale_encryption_keys of files/systemd/certificate-reload.sh."""

import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "files/systemd/certificate-reload.sh").read_text(encoding="utf-8")
FUNCTION = re.search(
    r"^drop_stale_encryption_keys\(\) \{\n.*?^\}\n", SCRIPT, re.MULTILINE | re.DOTALL
)

BACKEND = "cn=userRoot,cn=ldbm database,cn=plugins,cn=config"
KEYS = f"""dn: cn=AES,cn=encrypted attribute keys,{BACKEND}
objectClass: top
objectClass: extensibleObject
cn: AES
nsSymmetricKey:: c29tZSB3cmFwcGVkIGtleQ==

dn: cn=3DES,cn=encrypted attribute keys,{BACKEND}
objectClass: top
objectClass: extensibleObject
cn: 3DES
nsSymmetricKey:: b3RoZXIgd3JhcHBlZCBrZXk=
"""
# The folded form that 389-ds writes: a line of 78 characters continues on the
# next line, which starts with a space
FOLDED = """dn: cn=AES,cn=encrypted attribute keys,cn=userRoot,cn=ldbm database,cn=
 plugins,cn=config
objectClass: top
cn: AES
"""
OTHER = """dn: cn=config
cn: config
nsslapd-port: 389

dn: cn=userRoot,cn=ldbm database,cn=plugins,cn=config
cn: userRoot
"""
CONFIGURED = f"""dn: cn=telephoneNumber,cn=encrypted attributes,{BACKEND}
objectClass: top
cn: telephoneNumber
nsEncryptionAlgorithm: AES
"""


def drop(text):
    """Run the function on a file with text; return the new text and stderr."""
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "dse.ldif"
        path.write_text(text, encoding="utf-8")
        result = subprocess.run(
            [
                "bash",
                "-c",
                f'set -u\n{FUNCTION.group(0)}\ndrop_stale_encryption_keys "$1"',
                "x",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        return path.read_text(encoding="utf-8"), result.stderr


class DropStaleEncryptionKeysTest(unittest.TestCase):
    """The keys of the attribute encryption go when no attribute is encrypted."""

    def test_the_function_is_in_the_script(self):
        """The tests below read the real function of the script."""
        self.assertIsNotNone(FUNCTION)

    def test_the_keys_are_removed_and_the_rest_stays(self):
        """Both key entries go; the other entries keep their text."""
        text, err = drop(OTHER + "\n" + KEYS)
        self.assertNotIn("encrypted attribute keys", text)
        self.assertNotIn("nsSymmetricKey", text)
        self.assertIn("dn: cn=config\ncn: config\nnsslapd-port: 389", text)
        self.assertIn("dn: cn=userRoot,cn=ldbm database", text)
        self.assertIn("2 stale keys", err)

    def test_a_folded_dn_is_found(self):
        """The entry whose dn is folded over two lines is removed too."""
        text, _ = drop(OTHER + "\n" + FOLDED)
        self.assertNotIn("cn: AES", text)
        self.assertIn("cn: config", text)

    def test_configured_attributes_keep_the_keys(self):
        """With an encrypted attribute the old keys are the only way to the data."""
        original = OTHER + "\n" + CONFIGURED + "\n" + KEYS
        text, err = drop(original)
        self.assertEqual(text, original)
        self.assertIn("keys of the attribute encryption stay", err)

    def test_a_file_without_keys_is_not_changed(self):
        """Nothing to remove: the file stays byte for byte."""
        text, err = drop(OTHER)
        self.assertEqual(text, OTHER)
        self.assertEqual(err, "")

    def test_a_missing_file_is_no_error(self):
        """A server without dse.ldif at that path leaves the function quiet."""
        result = subprocess.run(
            [
                "bash",
                "-c",
                f"set -u\n{FUNCTION.group(0)}\ndrop_stale_encryption_keys /nonexistent",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)

    def test_the_keys_go_after_the_import_and_before_the_start(self):
        """A successful import is followed by the removal, then the server starts."""
        update = SCRIPT[SCRIPT.index("update_directory_server() {") :]
        self.assertLess(
            update.index("if ! import_directory_certificate"),
            update.index('drop_stale_encryption_keys "${instance_dir}/dse.ldif"'),
        )
        self.assertLess(
            update.index("drop_stale_encryption_keys"),
            update.index('systemctl start "dirsrv@${instance}"'),
        )

    def test_dse_ldif_is_in_the_backup(self):
        """A failed import puts the old dse.ldif back with the NSS files."""
        backup = SCRIPT[SCRIPT.index("backup_nss() {") : SCRIPT.index("run_step() {")]
        self.assertIn('"${instance_dir}/dse.ldif"', backup)


if __name__ == "__main__":
    unittest.main()
