"""Convert masked CI log files to JSON.

Usage: ci_log_to_json.py [--keep-text] DIRECTORY

Every *.log file under DIRECTORY gets a *.json file next to it, and the text
file is removed unless --keep-text is given. A log that already has a *.json
file next to it (the per-linter logs of Super-Linter) is left alone. The files
must be masked already (tests/mask_log.sh); the conversion only restructures
the text.

The document has these keys, in this order, so that a reader that truncates a
big file still sees the useful part first:
- source: the relative path of the text file
- meta: the "key: value" lines at the top of the file (result, commit, run)
- summary: the number of events per kind and whether anything failed
- events: the tasks, failures, recaps, stages and errors with their line number
- sections: the text of every "=== title ===" section as a list of lines; the
  excerpt sections are not repeated, because the events replace them
"""

import argparse
import json
import pathlib
import re
import sys

SECTION = re.compile(r"^=== (.*) ===$")
KEY_VALUE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*): (.*)$")
RECAP = re.compile(
    r"(?P<host>\S+)\s+: ok=(?P<ok>\d+)\s+changed=(?P<changed>\d+)"
    r"\s+unreachable=(?P<unreachable>\d+)\s+failed=(?P<failed>\d+)"
    r"(?:\s+skipped=(?P<skipped>\d+))?(?:\s+rescued=(?P<rescued>\d+))?"
    r"(?:\s+ignored=(?P<ignored>\d+))?"
)
EVENTS = (
    ("recap", RECAP),
    ("task", re.compile(r"TASK \[(?P<name>.*?)\]")),
    ("fatal", re.compile(r"fatal: \[(?P<host>[^\]]*)\]: (?P<what>[A-Z]+)")),
    ("failed_check", re.compile(r"FAILED for resource: (?P<resource>.*)")),
    ("stage", re.compile(r"##### (?P<name>.*)")),
    ("systemd_state", re.compile(r"systemd state: (?P<state>\S+)")),
    ("error", re.compile(r"\[ERROR\]|\bERROR\b|Error:")),
)
LIMIT = 500


def parse_header(lines):
    """Return the meta dict and the index of the first line after it."""
    meta = {}
    if not lines or not KEY_VALUE.match(lines[0]):
        return meta, 0
    index = 0
    while index < len(lines) and lines[index].strip():
        if SECTION.match(lines[index]):
            break
        match = KEY_VALUE.match(lines[index])
        if match:
            meta[match.group(1)] = match.group(2)
        index += 1
    return meta, index


def keep_section(section):
    """Tell whether a section has a title or any text."""
    has_text = any(line.strip() for line in section["lines"])
    return bool(section["title"] or has_text)


def find_event(text):
    """Return the event of a line or None."""
    for kind, pattern in EVENTS:
        match = pattern.search(text)
        if match:
            fields = {
                key: (int(value) if value.isdigit() else value)
                for key, value in match.groupdict().items()
                if value is not None
            }
            return kind, fields
    return None


def split_log(lines, start):
    """Return the sections and the events of the lines from start on."""
    sections = []
    events = []
    current = {"title": "", "lines": []}
    for number in range(start, len(lines)):
        line = lines[number]
        match = SECTION.match(line)
        if match:
            if keep_section(current):
                sections.append(current)
            current = {"title": match.group(1), "lines": []}
            continue
        current["lines"].append(line)
        if current["title"].startswith("Excerpt"):
            continue
        found = find_event(line)
        if found:
            kind, fields = found
            event = {
                "line": number + 1,
                "section": current["title"],
                "kind": kind,
            }
            event.update(fields)
            event["text"] = line[:LIMIT]
            events.append(event)
    if keep_section(current):
        sections.append(current)
    return sections, events


def convert(text, source=""):
    """Return the JSON document of one masked text log."""
    lines = text.splitlines()
    meta, start = parse_header(lines)
    sections, events = split_log(lines, start)
    kept = [s for s in sections if not s["title"].startswith("Excerpt")]
    dropped = [s["title"] for s in sections if s["title"].startswith("Excerpt")]
    counts = {}
    for event in events:
        counts[event["kind"]] = counts.get(event["kind"], 0) + 1
    failed = bool(
        counts.get("fatal")
        or counts.get("failed_check")
        or any(e["kind"] == "recap" and e.get("failed", 0) for e in events)
    )
    return {
        "source": source,
        "meta": meta,
        "summary": {
            "events": counts,
            "failed": failed,
            "lines": len(lines),
            "dropped_sections": dropped,
        },
        "events": events,
        "sections": kept,
    }


def convert_tree(root, keep_text=False):
    """Convert every text log under root and return the converted paths."""
    root = pathlib.Path(root)
    done = []
    for path in sorted(root.rglob("*.log")):
        target = path.with_suffix(".json")
        if target.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        document = convert(text, path.relative_to(root).as_posix())
        target.write_text(
            json.dumps(document, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        if not keep_text:
            path.unlink()
        done.append(target)
    return done


def main(argv=None):
    """Run the conversion from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    parser.add_argument("--keep-text", action="store_true")
    args = parser.parse_args(argv)
    convert_tree(args.directory, args.keep_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
