"""Tests of tests/galaxy_pin.py."""

import json
import pathlib
import sys
import tempfile
import unittest

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import galaxy_pin  # noqa: E402  pylint: disable=wrong-import-position

REPOSITORY = "https://github.com/ansible-collections/community.general"


def write_manifest(root, name, version, repository):
    """Create the MANIFEST.json of an installed collection."""
    namespace, short = name.split(".")
    folder = pathlib.Path(root) / "ansible_collections" / namespace / short
    folder.mkdir(parents=True)
    info = {"namespace": namespace, "name": short, "version": version}
    if repository is not None:
        info["repository"] = repository
    (folder / "MANIFEST.json").write_text(
        json.dumps({"collection_info": info}), encoding="utf-8"
    )


class UrlAndTagTest(unittest.TestCase):
    """The clone URL and the tag of a version."""

    def test_git_url(self):
        """A .git suffix is added once, and only https is accepted."""
        self.assertEqual(galaxy_pin.git_url(REPOSITORY), REPOSITORY + ".git")
        self.assertEqual(galaxy_pin.git_url(REPOSITORY + ".git/"), REPOSITORY + ".git")
        self.assertIsNone(galaxy_pin.git_url("git@github.com:a/b.git"))
        self.assertIsNone(galaxy_pin.git_url(None))
        self.assertIsNone(galaxy_pin.git_url(""))

    def test_find_tag(self):
        """The version, or the version with a leading v, is a tag."""
        self.assertEqual(galaxy_pin.find_tag({"1.2.3", "v1.2.4"}, "1.2.3"), "1.2.3")
        self.assertEqual(galaxy_pin.find_tag({"v1.2.4"}, "1.2.4"), "v1.2.4")
        self.assertIsNone(galaxy_pin.find_tag({"1.2.3"}, "1.2.4"))


class BuildTest(unittest.TestCase):
    """The entries of the installed collections."""

    def test_entries_and_rendered_yaml(self):
        """The rendered file is YAML with one git entry per collection."""
        with tempfile.TemporaryDirectory() as root:
            write_manifest(root, "community.general", "9.5.1", REPOSITORY)
            write_manifest(
                root,
                "ansible.posix",
                "1.6.0",
                "https://github.com/ansible-collections/ansible.posix/",
            )
            tags = {"9.5.1", "v1.6.0"}
            entries, problems = galaxy_pin.build_entries(root, lambda url: tags)
        self.assertEqual(problems, [])
        self.assertEqual(
            entries,
            [
                (
                    "ansible.posix",
                    "https://github.com/ansible-collections/ansible.posix.git",
                    "v1.6.0",
                ),
                ("community.general", REPOSITORY + ".git", "9.5.1"),
            ],
        )
        document = yaml.safe_load(galaxy_pin.render(entries))
        self.assertEqual(len(document["collections"]), 2)
        self.assertEqual(document["collections"][1]["type"], "git")
        self.assertEqual(document["collections"][1]["version"], "9.5.1")

    def test_problems(self):
        """No repository and no tag are reported, not guessed."""
        with tempfile.TemporaryDirectory() as root:
            write_manifest(root, "community.dns", "3.0.0", None)
            write_manifest(root, "community.crypto", "2.0.0", REPOSITORY)
            entries, problems = galaxy_pin.build_entries(root, lambda url: set())
        self.assertEqual(entries, [])
        self.assertEqual(len(problems), 2)

    def test_existing_file_is_kept_on_problems(self):
        """main() writes nothing when a collection cannot be pinned."""
        with tempfile.TemporaryDirectory() as root:
            write_manifest(root, "community.dns", "3.0.0", None)
            output = pathlib.Path(root) / "requirements-git.yml"
            output.write_text("keep\n", encoding="utf-8")
            self.assertEqual(galaxy_pin.main(["x", root, str(output)]), 1)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep\n")


if __name__ == "__main__":
    unittest.main()
