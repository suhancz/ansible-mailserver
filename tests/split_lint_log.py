"""Split the JSON worker results of Super-Linter into one masked file per linter.

Usage: split_lint_log.py INPUT_DIR OUTPUT_DIR [--target PATH ...]

INPUT_DIR holds super-linter-worker-results-*.json. OUTPUT_DIR gets:
- lint.log: the summary, the failed linters and the confirmation of targets
- index.json: one entry per linter run
- linters/NAME.log and linters/NAME.json: the masked output of one run
The text of every record passes through tests/mask_log.sh before it is
written; if masking fails, the text is withheld.
"""

import argparse
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
MASK = HERE / "mask_log.sh"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
PREFIX = "super-linter-worker-results-"


def records(text):
    """Return the dict records of a JSON document or of JSON lines."""
    try:
        data = json.loads(text)
    except ValueError:
        data = []
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    data.append(json.loads(line))
                except ValueError:
                    pass
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def mask_text(text):
    """Strip colour codes and mask secrets with mask_log.sh."""
    plain = ANSI.sub("", text or "")
    if not plain:
        return ""
    try:
        done = subprocess.run(
            ["bash", str(MASK)],
            input=plain,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "masking failed, text withheld"
    return done.stdout


def slug(text):
    """Return a safe file name part."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_") or "linter"


def tool_of(command):
    """Return the program name of a command line."""
    words = str(command).split()
    return pathlib.PurePath(words[0]).name if words else "unknown"


def collect(root, mask=mask_text):
    """Return one masked entry per worker record."""
    entries = []
    used = {}
    for path in sorted(pathlib.Path(root).rglob(PREFIX + "*.json")):
        group = slug(path.stem[len(PREFIX) :])
        text = path.read_text(errors="replace")
        for item in records(text):
            used[group] = used.get(group, 0) + 1
            exitval = str(item.get("Exitval", "unknown"))
            entries.append(
                {
                    "name": group + "-" + str(used[group]),
                    "group": group,
                    "tool": tool_of(item.get("Command")),
                    "command": mask(str(item.get("Command"))),
                    "exit": exitval,
                    "passed": exitval == "0",
                    "stdout": mask(str(item.get("Stdout") or "")),
                    "stderr": mask(str(item.get("Stderr") or "")),
                }
            )
    return entries


def write(entries, out, targets):
    """Write the files of all entries and the summary."""
    out = pathlib.Path(out)
    (out / "linters").mkdir(parents=True, exist_ok=True)
    index = []
    for entry in entries:
        base = "linters/" + entry["name"]
        body = (
            "command: "
            + entry["command"]
            + "\nexit: "
            + entry["exit"]
            + "\n\n=== stdout ===\n"
            + entry["stdout"]
            + "\n=== stderr ===\n"
            + entry["stderr"]
            + "\n"
        )
        (out / (base + ".log")).write_text(body, encoding="utf-8")
        (out / (base + ".json")).write_text(
            json.dumps(entry, indent=2) + "\n", encoding="utf-8"
        )
        index.append(
            {
                "name": entry["name"],
                "group": entry["group"],
                "tool": entry["tool"],
                "exit": entry["exit"],
                "passed": entry["passed"],
                "log": base + ".log",
                "json": base + ".json",
                "bytes": len(body.encode("utf-8")),
            }
        )
    (out / "index.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8"
    )
    failed = [item for item in index if not item["passed"]]
    lines = [
        "linter runs: " + str(len(index)) + ", failed: " + str(len(failed)),
        "details: index.json, one file per run in lint/linters/",
        "",
        "=== failed linters ===",
    ]
    lines += [
        item["name"]
        + " ("
        + item["tool"]
        + ") exit "
        + item["exit"]
        + " -> lint/"
        + item["log"]
        for item in failed
    ] or ["none"]
    if targets:
        lines += ["", "=== checked targets ==="]
        for target in targets:
            found = sorted(
                {
                    e["tool"] + " exit " + e["exit"]
                    for e in entries
                    if target in e["command"]
                }
            )
            lines.append(target + ": " + (", ".join(found) or "not confirmed"))
    (out / "lint.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return index


def main(argv=None):
    """Run the split from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir")
    parser.add_argument("output_dir")
    parser.add_argument("--target", action="append", default=[])
    args = parser.parse_args(argv)
    write(collect(args.input_dir), args.output_dir, args.target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
