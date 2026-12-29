"""Split the JSON worker results of Super-Linter into one masked file per linter.

Usage: split_lint_log.py INPUT_DIR OUTPUT_DIR [--target PATH ...]
           [--jscpd-log FILE] [--fail-on-duplicates]

INPUT_DIR holds super-linter-worker-results-*.json. OUTPUT_DIR gets:
- lint.log: the summary, the failed linters, the folders with too many
  duplicates and the confirmation of targets
- index.json: one entry per linter run
- linters/NAME.log and linters/NAME.json: the masked output of one run
- jscpd-folders.json: one entry per folder of the jscpd log (--jscpd-log),
  the worst folder first, with the clones that make the duplicates
The text of every record passes through tests/mask_log.sh before it is
written; if masking fails, the text is withheld.

With --fail-on-duplicates the exit status is 1 when a folder has more
duplicates than its threshold, or when the jscpd log has no folder at all.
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
SECTION = re.compile(r"^=== jscpd: (.+) \(threshold (\d+(?:\.\d+)?)\) ===$")
TOTAL = re.compile(
    r"^\W*Total:\W+(\d+)\W+(\d+)\W+(\d+)\W+(\d+)\W+(\d+) \((\d+(?:\.\d+)?)%\)"
)
CLONE_FIRST = re.compile(r"^ - (\S+) \[([^\]]+)\] \((\d+) lines, \d+ tokens\)")
CLONE_SECOND = re.compile(r"^   (\S+) \[([^\]]+)\]")
TOO_MANY = "ERROR: jscpd found too many duplicates"
FINDING = re.compile(
    r"(:\d+(:\d+)?[: ]|\bSC\d{4}\b|\b[EWCRF]\d{4}\b|error|warn|fail|\u2716|\[subject)",
    re.IGNORECASE,
)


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


def findings(entry, limit=20):
    """Return the lines of a linter run that name a problem, at most limit.

    The lines that look like a finding (a file with a line number, a rule id,
    error, warning, failed) come first; a run without such a line gives its
    first lines, so that lint.log says what went wrong without the file of the
    run.
    """
    text = entry["stdout"] + "\n" + entry["stderr"]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    picked = [line for line in lines if FINDING.search(line)] or lines
    return [line[:200] for line in picked[:limit]]


def parse_jscpd(text):
    """Return one entry per folder of the jscpd log, the worst folder first.

    The log has one block per folder: a line "=== jscpd: FOLDER (threshold N)
    ===", the clones that jscpd prints and its table, whose last row is the
    total of the folder.
    """
    folders = []
    current = None
    for line in text.splitlines():
        line = line.rstrip()
        match = SECTION.match(line)
        if match:
            current = {
                "folder": match.group(1),
                "threshold": float(match.group(2)),
                "files": 0,
                "lines": 0,
                "clones": 0,
                "duplicated_lines": 0,
                "percent": 0.0,
                "error": False,
                "clone_list": [],
            }
            folders.append(current)
            continue
        if current is None:
            continue
        total = TOTAL.match(line)
        first = CLONE_FIRST.match(line)
        second = CLONE_SECOND.match(line)
        if total:
            current["files"] = int(total.group(1))
            current["lines"] = int(total.group(2))
            current["clones"] = int(total.group(4))
            current["duplicated_lines"] = int(total.group(5))
            current["percent"] = float(total.group(6))
        elif line.startswith(TOO_MANY):
            current["error"] = True
        elif first:
            current["clone_list"].append(
                {
                    "first": first.group(1) + " [" + first.group(2) + "]",
                    "lines": int(first.group(3)),
                    "second": "",
                }
            )
        elif (
            second and current["clone_list"] and not current["clone_list"][-1]["second"]
        ):
            current["clone_list"][-1]["second"] = (
                second.group(1) + " [" + second.group(2) + "]"
            )
    for folder in folders:
        folder["over"] = folder["error"] or folder["percent"] > folder["threshold"]
    return sorted(folders, key=lambda item: (-item["percent"], item["folder"]))


def duplicate_lines(folders):
    """Return the lines of the summary about the duplicates of the folders."""
    over = [item for item in folders if item["over"]]
    lines = [
        "=== duplicates per folder ===",
        "folders: "
        + str(len(folders))
        + ", over the threshold: "
        + str(len(over))
        + " (details: jscpd-folders.json, worst folder first)",
    ]
    for item in over:
        lines.append(
            item["folder"]
            + ": "
            + str(item["percent"])
            + "% over "
            + str(item["threshold"])
            + "% ("
            + str(item["duplicated_lines"])
            + " of "
            + str(item["lines"])
            + " lines, "
            + str(item["clones"])
            + " clones)"
        )
        lines += [
            "  "
            + c["first"]
            + " <-> "
            + c["second"]
            + " ("
            + str(c["lines"])
            + " lines)"
            for c in item["clone_list"]
        ]
    if not over and folders:
        worst = folders[0]
        lines.append(
            "highest: " + worst["folder"] + " with " + str(worst["percent"]) + "%"
        )
    return lines


def write(entries, out, targets, folders=None):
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
    if failed:
        by_name = {entry["name"]: entry for entry in entries}
        lines += ["", "=== findings of the failed linters ==="]
        for item in failed:
            lines += [item["name"] + " (" + item["tool"] + "):"]
            lines += ["  " + text for text in findings(by_name[item["name"]])]
    if folders is not None:
        (out / "jscpd-folders.json").write_text(
            json.dumps(folders, indent=2) + "\n", encoding="utf-8"
        )
        lines += [""] + duplicate_lines(folders)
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
    parser.add_argument("--jscpd-log")
    parser.add_argument("--fail-on-duplicates", action="store_true")
    args = parser.parse_args(argv)
    folders = None
    if args.jscpd_log:
        path = pathlib.Path(args.jscpd_log)
        text = (
            path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        )
        folders = parse_jscpd(mask_text(text))
    write(collect(args.input_dir), args.output_dir, args.target, folders)
    if args.fail_on_duplicates and (
        not folders or any(item["over"] for item in folders)
    ):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
