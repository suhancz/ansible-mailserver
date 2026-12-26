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

    def test_the_test_jobs_that_need_collections(self):
        """A TEST_SCRIPT that installs the collections does it before the playbook.

        Many quick tests use only builtin modules and install nothing; the
        ones that call the script must call it before ansible-playbook.
        """
        text = read(".github/workflows/tests-unit.yml")
        scripts = [
            block.split("\n          - name:")[0]
            for block in re.split(r"script: \|\n", text)[1:]
            if "collections/install.sh" in block.split("\n          - name:")[0]
        ]
        self.assertGreaterEqual(len(scripts), 1)
        for script in scripts:
            self.assertLess(
                script.index("collections/install.sh"),
                script.index("ansible-playbook "),
            )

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
        text = read("docker/mailserver-converge.sh")
        folder = text.index("export ANSIBLE_COLLECTIONS_PATH=")
        install = text.index("collections/install.sh")
        run = text.index("ansible_mailserver/install.sh")
        self.assertLess(folder, install)
        self.assertLess(install, run)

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
        # install.sh --tooling-only installs the collections into that folder
        # with the script that is copied next to the requirements
        copy = text.index(
            "COPY collections/install.sh /tmp/install/collections/install.sh"
        )
        self.assertLess(copy, text.index("install.sh --tooling-only"))

    def test_one_script_installs_the_collections(self):
        """Only collections/install.sh runs ansible-galaxy to install them."""
        for name in (
            "install.sh",
            "Dockerfile",
            "docker/mailserver-converge.sh",
            "docker/mailserver-packages.sh",
            "tests/vpn_routing_container.sh",
            ".github/workflows/tests.yml",
            ".github/workflows/tests-unit.yml",
            ".github/workflows/linter.yml",
        ):
            self.assertNotIn("ansible-galaxy collection install", read(name), name)
        self.assertIn(
            "ansible-galaxy collection install", read("collections/install.sh")
        )
        self.assertIn('"$(dirname "$1")/install.sh" --upgrade', read("install.sh"))


if __name__ == "__main__":
    unittest.main()
