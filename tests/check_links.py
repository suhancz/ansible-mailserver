#!/usr/bin/env python3
"""Check that relative Markdown links and heading anchors resolve."""

import os
import re
import sys
from urllib.parse import unquote

SKIP_DIRS = {".git", ".ansible", "node_modules"}
LINK = re.compile(r"\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)\s*$")
LINE_ANCHOR = re.compile(r"^L\d+(-L\d+)?$")
CODE_SPAN = re.compile(r"`[^`]*`")


def slug(text):
    """Return the anchor that GitHub makes from a heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\s+#+$", "", text).lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def visible_lines(path):
    """Yield the numbered lines of a file that are outside code fences."""
    fenced = False
    with open(path, encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
                continue
            if not fenced:
                yield number, line.rstrip("\n")


def anchors(path):
    """Return the heading anchors of a Markdown file."""
    seen = {}
    found = set()
    for _, line in visible_lines(path):
        match = HEADING.match(line)
        if not match:
            continue
        base = slug(match.group(1))
        count = seen.get(base, 0)
        seen[base] = count + 1
        found.add(base if count == 0 else f"{base}-{count}")
    return found


def markdown_files(root):
    """Yield every Markdown file below the root."""
    for folder, names, files in os.walk(root):
        names[:] = [name for name in names if name not in SKIP_DIRS]
        for name in files:
            if name.endswith(".md"):
                yield os.path.join(folder, name)


def link_problem(root, real, target, cache):
    """Return what is wrong with one relative link, or an empty string."""
    base = os.path.dirname(real)
    file_part, _, fragment = target.partition("#")
    file_part = unquote(file_part)
    if not file_part:
        resolved = real
    elif file_part.startswith("/"):
        resolved = os.path.join(root, file_part.lstrip("/"))
    else:
        resolved = os.path.join(base, file_part)
    resolved = os.path.realpath(resolved)
    if not os.path.exists(resolved):
        return "target does not exist"
    skip = not fragment or LINE_ANCHOR.match(fragment)
    if skip or not (os.path.isfile(resolved) and resolved.endswith(".md")):
        return ""
    if resolved not in cache:
        cache[resolved] = anchors(resolved)
    if unquote(fragment).lower() not in cache[resolved]:
        return "heading anchor not found"
    return ""


def file_errors(root, path, cache):
    """Return the broken links of one Markdown file."""
    real = os.path.realpath(path)
    name = os.path.relpath(path, root)
    errors = []
    for number, line in visible_lines(real):
        text = CODE_SPAN.sub("", line)
        for target in LINK.findall(text):
            if SCHEME.match(target) or target.startswith("//"):
                continue
            problem = link_problem(root, real, target, cache)
            if problem:
                errors.append(f"{name}:{number}: {target}: {problem}")
    return errors


def check(root):
    """Return the broken relative links and anchors below the root."""
    root = os.path.realpath(root)
    cache = {}
    errors = []
    for path in markdown_files(root):
        errors.extend(file_errors(root, path, cache))
    return errors


def main():
    """Print the broken links and return the exit status."""
    here = os.path.dirname(os.path.realpath(__file__))
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(here)
    errors = check(root)
    for error in errors:
        print(error)
    print(f"Markdown link check: {len(errors)} broken")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
