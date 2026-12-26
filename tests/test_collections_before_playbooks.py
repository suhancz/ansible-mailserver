"""Every playbook run sets the collections folder and has the collections."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(name):
    """The text of a file of the repository."""
    return (ROOT / name).read_text()


class CollectionsBeforePlaybooksTest(unittest.TestCase):
    """The folder is set, and the collections are there, before ansible-playbook."""

    def assert_order(self, text, name, installer=True):
        """Folder, then the installer, then the first playbook run."""
        playbook = text.index("ansible-playbook ")
        folder = text.index("export ANSIBLE_COLLECTIONS_PATH=")
        self.assertLess(folder, playbook, name)
        if installer:
            install = text.index("collections/install.sh")
            self.assertLess(folder, install, name)
            self.assertLess(install, playbook, name)

    def test_the_test_jobs_of_tests_yml(self):
        """Each TEST_SCRIPT that runs a playbook installs the collections first."""
        text = read(".github/workflows/tests.yml")
        scripts = [
            block
            for block in re.split(r"TEST_SCRIPT: \|\n", text)[1:]
            if "ansible-playbook " in block.split("        run:")[0]
        ]
        self.assertGreaterEqual(len(scripts), 2)
        for script in scripts:
            self.assert_order(script.split("        run:")[0], "tests.yml")

    def test_the_vpn_routing_container(self):
        """The VPN test installs the collections before the playbooks."""
        text = read("tests/vpn_routing_container.sh")
        self.assertIn("bash tests/vpn_routing.sh", text)
        folder = text.index("export ANSIBLE_COLLECTIONS_PATH=")
        install = text.index("collections/install.sh")
        self.assertLess(folder, install)
        self.assertLess(install, text.index("bash tests/vpn_routing.sh"))

    def test_the_converge_script(self):
        """The converge script checks the collections before it runs the role."""
        self.assert_order(read("docker/mailserver-converge.sh"), "converge")

    def test_the_package_script(self):
        """The package script knows the folder that the Dockerfile fills."""
        self.assert_order(
            read("docker/mailserver-packages.sh"), "packages", installer=False
        )

    def test_the_dockerfile(self):
        """The image installs the collections into the folder it sets."""
        text = read("Dockerfile")
        self.assertIn(
            "ENV ANSIBLE_COLLECTIONS_PATH=/usr/share/ansible/collections", text
        )
        self.assertRegex(
            text,
            r"collections/install\.sh \\\n\s+/tmp/install/collections/requirements\.yml \\\n"
            r'\s+"\$\{ANSIBLE_COLLECTIONS_PATH\}"',
        )

    def test_one_script_installs_the_collections(self):
        """Only collections/install.sh runs ansible-galaxy to install them."""
        for name in (
            "install.sh",
            "Dockerfile",
            "docker/mailserver-converge.sh",
            "docker/mailserver-packages.sh",
            "tests/vpn_routing_container.sh",
            ".github/workflows/tests.yml",
            ".github/workflows/linter.yml",
        ):
            self.assertNotIn("ansible-galaxy collection install", read(name), name)
        self.assertIn(
            "ansible-galaxy collection install", read("collections/install.sh")
        )
        self.assertIn('"$(dirname "$1")/install.sh" --upgrade', read("install.sh"))


if __name__ == "__main__":
    unittest.main()
