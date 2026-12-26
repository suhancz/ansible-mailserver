#!/usr/bin/env python3
"""Write collections/requirements-git.yml from the collections that Galaxy installed.

The file names, for every installed collection, the repository from its
MANIFEST.json and the release tag of the installed version. It is the fallback
of tests/galaxy_install.sh for the times when Galaxy does not answer.

Usage: galaxy_pin.py COLLECTIONS_PATH OUTPUT_FILE
"""

import json
import subprocess
import sys
from pathlib import Path

HEADER = """---
# Written by tests/galaxy_pin.py (workflow collections-pin.yml) after every
# successful download from Galaxy: the repository and the release tag of each
# collection that Galaxy installed. tests/galaxy_install.sh installs from here
# when Galaxy does not answer. Do not edit by hand.
"""


def git_url(repository):
    """The https clone URL of a repository field, or None."""
    url = (repository or "").strip().rstrip("/")
    if not url.startswith("https://"):
        return None
    return url if url.endswith(".git") else url + ".git"


def remote_tags(url):
    """The names of the tags of a remote repository."""
    result = subprocess.run(
        ["git", "ls-remote", "--tags", url],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return {
        line.split("refs/tags/", 1)[1].removesuffix("^{}")
        for line in result.stdout.splitlines()
        if "refs/tags/" in line
    }


def find_tag(tags, version):
    """The tag of a version: the version itself or with a leading v."""
    for candidate in (version, f"v{version}"):
        if candidate in tags:
            return candidate
    return None


def installed(root):
    """Yield (name, version, repository) of each collection below root."""
    pattern = "ansible_collections/*/*/MANIFEST.json"
    for manifest in sorted(Path(root).glob(pattern)):
        info = json.loads(manifest.read_text(encoding="utf-8"))["collection_info"]
        name = f"{info['namespace']}.{info['name']}"
        yield name, info["version"], info.get("repository")


def build_entries(root, tags_of=remote_tags):
    """Return (entries, problems); an entry is (name, url, tag)."""
    entries, problems = [], []
    for name, version, repository in installed(root):
        url = git_url(repository)
        if url is None:
            problems.append(f"{name}: no https repository in MANIFEST.json")
            continue
        tag = find_tag(tags_of(url), version)
        if tag is None:
            problems.append(f"{name}: no tag for {version} in {url}")
            continue
        entries.append((name, url, tag))
    return entries, problems


def render(entries):
    """The text of requirements-git.yml."""
    lines = [HEADER.rstrip("\n"), "collections:"]
    for name, url, tag in entries:
        lines += [
            f"  # {name}",
            f"  - name: {url}",
            "    type: git",
            f"    version: {tag}",
        ]
    return "\n".join(lines) + "\n"


def main(argv):
    """Write the file; leave it as it is when nothing can be pinned."""
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    entries, problems = build_entries(argv[1])
    for problem in problems:
        print(f"WARNING: {problem}", file=sys.stderr)
    if not entries or problems:
        print("Not written: every collection needs a repository and a tag.")
        return 1
    Path(argv[2]).write_text(render(entries), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
