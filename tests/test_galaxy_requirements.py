"""The git fallback names the same collections as the Galaxy requirements."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLLECTIONS = ROOT / "collections"


def galaxy_names():
    """The collection names of requirements.yml."""
    text = (COLLECTIONS / "requirements.yml").read_text()
    return set(re.findall(r"^\s*- name: (\S+)\s*$", text, re.M))


def git_entries():
    """The (collection, repository URL) pairs of requirements-git.yml."""
    text = (COLLECTIONS / "requirements-git.yml").read_text()
    return re.findall(r"^\s*# (\S+)\n\s*- name: (\S+)\n", text, re.M)


class GalaxyRequirementsTest(unittest.TestCase):
    """The Galaxy and the git requirements agree."""

    def test_every_collection_has_a_git_entry(self):
        """A collection missing from the fallback is missing from the build.

        The fallback installs with --no-deps, so it also names the
        dependencies that Galaxy installs (community.library_inventory_
        filtering_v1 of community.dns): it may have more entries.
        """
        names = {name for name, _ in git_entries()}
        self.assertLessEqual(galaxy_names(), names)

    def test_the_repository_is_named_like_the_collection(self):
        """community.mysql is cloned from community.mysql.git, not another name.

        A collection name may end in _v1 for a major version of a repository
        that has no such suffix (community.library_inventory_filtering).
        """
        for name, url in git_entries():
            repository = re.sub(r"_v\d+$", "", name)
            self.assertEqual(
                url,
                f"https://github.com/ansible-collections/{repository}.git",
                name,
            )

    def test_no_entry_follows_a_branch(self):
        """community.mysql on main only redirects to ansible.mysql."""
        text = (COLLECTIONS / "requirements-git.yml").read_text()
        versions = re.findall(r"^\s*version: (\S+)\s*$", text, re.M)
        self.assertEqual(len(versions), len(git_entries()))
        for version in versions:
            self.assertRegex(version, r"^v?\d+\.\d+\.\d+$")

    def test_the_roles_collections_are_required(self):
        """The collections of the tasks are in the requirements."""
        used = set()
        for task in (ROOT / "tasks").glob("*.yml"):
            used |= set(
                re.findall(
                    r"^\s*(?:- )?(community\.[a-z]+|ansible\.posix)\.[a-z_]+:",
                    task.read_text(),
                    re.M,
                )
            )
        self.assertLessEqual(used, galaxy_names())


if __name__ == "__main__":
    unittest.main()
