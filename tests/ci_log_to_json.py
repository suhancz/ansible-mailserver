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
- summary: whether anything failed, the names of the failed tasks, the
  optional keys below, the failure events (fatal errors, failed checks, failed
  stage lines of the test scripts ("##### name: FAILED ..."), recaps with
  failures and errors, each with the task that ran before it; at most 30, the
  most telling first; the text and the name of an event are cut at 200
  characters, the events keep 500), the number of events per kind and the
  dropped sections; the cause of a failure is in the first lines of the file,
  however long the log is. A fatal event also has the keys rc, msg, stderr and
  stdout of the failed task (when the line has them): up to 3000 characters
  each, the first ones of msg and the last ones of stdout and stderr, because
  the text of an event is cut and a command prints its error at the end of its
  output. When the log has an Ansible recap, "failed" follows it: fatal lines
  that the recap does not count (rescued or ignored tasks, for example a test
  that expects a refusal) are no failures; they stay in the events and are
  counted in "rescued_failures".
  "last_task" and "last_lines" (the last 80 lines, each cut at 300
  characters) are there when a result line of the header says that the job
  failed but the log has no failure event (a step after the deployment, a
  timeout, a check that does not print FAILED): the cause stands at the end
  of the log, which a reader that truncates a big file does not reach.
  The optional keys stand before the failures, because a log with many
  failures is long. "host_diagnostics" is the state of the host at a failed
  request (at most 120 lines: the banned addresses of fail2ban, the listen
  queue of port 443, plain TCP, what could drop the port (firewalld, nftables,
  iptables, kernel settings) and the DoH of DNSDist on
  the loopback, from the title of the fail2ban list to the title of the Apache
  log). "doh_diagnostics" is only there when the full build
  printed the diagnostics of a failed DoH request: the status line, the
  headers, the first bytes of the body and the Apache lines for http2 and the
  proxy (at most 80 lines; the debug lines of the initialisation of the proxy
  workers are left out). "module_checks" (the lines that start with
  module-check: of tasks/httpd.yml: the packages with their vendor, the names
  of all modules of httpd -M and its other output) and "apache_modules"
  (every module that httpd -M listed anywhere in the log, at most 200, each
  once) are only there when the log has them
- events: the tasks, failures, recaps, stages and errors with their line number
- sections: the text of every "=== title ===" section as a list of lines; the
  excerpt sections are not repeated, because the events replace them
"""

import argparse
import json
import pathlib
import re
import sys
from collections import Counter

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
    # A check of a test script that failed, e.g. "##### dns-views: FAILED ..."
    ("failed_stage", re.compile(r"##### (?P<name>[A-Za-z-]+: FAILED .*)")),
    ("stage", re.compile(r"##### (?P<name>.*)")),
    ("systemd_state", re.compile(r"systemd state: (?P<state>\S+)")),
    ("error", re.compile(r"\[ERROR\]|\bERROR\b|Error:")),
)
LIMIT = 500
# The text and the name of an event in the failures of the summary
FAILURE_TEXT_LIMIT = 200
# The error of a failed task: the keys of its result that say what went wrong
FIELD_LIMIT = 3000
# The output of a command ends with its error, so these keep their last part
TAIL_FIELDS = ("stdout", "stderr")
RESULT_FIELDS = {
    key: re.compile(rf'"{key}": "((?:[^"\\]|\\.)*)"')
    for key in ("msg", "stderr", "stdout")
}
RETURN_CODE = re.compile(r'"rc": (\d+)')
# Events that say what failed, and the task that ran before them is added
FAILURE_KINDS = ("fatal", "failed_check", "failed_stage", "error")
# The order of the failures in the summary: the fatal ones first
FAILURE_ORDER = {
    "fatal": 0,
    "failed_check": 0,
    "failed_stage": 0,
    "recap": 1,
    "error": 2,
}
MAX_FAILURES = 30
# The diagnostics of a failed DoH request (tests/container_deploy.sh): they
# start at the title of the first request and end at the title of the next
# topic; the lines of the status, the headers, the bytes of the body and the
# Apache log for http2 and the proxy are copied to the summary
DIAGNOSE_PREFIX = "##### diagnose: "
DOH_START = "testhost: one DoH request from the default source"
DOH_STOP = "testhost: error log of Apache (last 25 lines)"
DOH_LINE = re.compile(
    r"< \S|HTTP/[0-9.]+ \d{3}|\bAH\d{5}\b|proxy_http2|h2_proxy|\[http2:"
    r"|^\d{7} |curl: \(\d+\)"
    r"|^\* (?:Connected to|using HTTP|Operation timed out|Connection timed out)"
    r"|^> (?:POST|content-length|transfer-encoding)"
    r"|/tmp/doh-body|^port \d+: connect|status: \w+|flags:"
)
# The debug lines of the initialisation of the proxy workers, which Apache logs
# at every start and which fill the lines of the diagnostics
DOH_NOISE = re.compile(r"\bAH00(?:925|927|930)\b")
MAX_DOH_LINES = 80
DOH_LINE_LIMIT = 220
# The state of the host at the failed request (tests/container_deploy.sh): the
# banned addresses of fail2ban, the listen queue, plain TCP, the firewall rules
# and the DoH of DNSDist on the loopback. These lines start at the title of the
# list of banned addresses and end at the title of the Apache log; every line is
# copied, because the Apache lines of the DoH diagnostics fill their 80 lines
HOST_START = "testhost: fail2ban banned"
HOST_STOP = DOH_STOP
MAX_HOST_LINES = 120
HOST_LINE_LIMIT = 480
# The line of tasks/httpd.yml with the Apache packages and modules, and the
# modules of httpd -M, which any test may print ("name_module (shared)")
MODULE_CHECK = "module-check:"
APACHE_MODULE = re.compile(r"\b[a-z][a-z0-9_]*_module \((?:shared|static)\)")
MAX_MODULE_CHECKS = 12
MODULE_LINE_LIMIT = 4000
MAX_APACHE_MODULES = 200
# The last topic of diagnose_acme (tests/container_deploy.sh): the msg, stderr
# and stdout values of the failed task, at most 10 lines of 480 characters
FAILURE_TITLE = "testhost: msg, stderr and stdout of the failure"
STAGE_PREFIX = re.compile(r"^##### [A-Za-z-]+: ")
MAX_MESSAGES = 12
MESSAGE_LINE_LIMIT = 4000
# A result line of the header with another value than these means a failed job
PASSED_RESULTS = ("success", "skipped", "")
# The end of a log whose result says failure but which has no failure event
MAX_LAST_LINES = 80
LAST_LINE_LIMIT = 300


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


def decode_field(raw):
    """Return the text of the body of a JSON string, or raw if it is no JSON."""
    try:
        return json.loads(f'"{raw}"')
    except ValueError:
        return raw


def fatal_details(line):
    """Return rc, msg, stderr and stdout of a fatal line, if it has them.

    Only the part after the arrow is read, so that the words of the command
    line of a task do not match. Every text is cut at FIELD_LIMIT: msg keeps
    its first characters, the fields of TAIL_FIELDS their last ones.
    """
    _, arrow, result = line.partition(" => ")
    if not arrow:
        return {}
    details: dict[str, int | str] = {}
    code = RETURN_CODE.search(result)
    if code:
        details["rc"] = int(code.group(1))
    for key, pattern in RESULT_FIELDS.items():
        match = pattern.search(result)
        if match and match.group(1):
            text = decode_field(match.group(1))
            if key in TAIL_FIELDS:
                text = text[-FIELD_LIMIT:]
            details[key] = text[:FIELD_LIMIT]
    return details


def split_log(lines, start):
    """Return the sections and the events of the lines from start on."""
    sections = []
    events = []
    current = {"title": "", "lines": []}
    last_task = ""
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
            if kind == "task":
                last_task = str(fields.get("name", ""))
            elif kind in FAILURE_KINDS and last_task:
                event["task"] = last_task
            if kind == "fatal":
                event.update(fatal_details(line))
            event["text"] = line[:LIMIT]
            events.append(event)
    if keep_section(current):
        sections.append(current)
    return sections, events


def collect_failures(events):
    """Return the failure events (most telling first) and the failed tasks.

    The text and the name of an event are cut at FAILURE_TEXT_LIMIT: the same
    check fails many times in a row, and the long lines would fill the summary.
    """
    chosen = [
        dict(event)
        for event in events
        if event["kind"] in FAILURE_KINDS
        or (event["kind"] == "recap" and event.get("failed", 0))
    ]
    chosen.sort(key=lambda event: (FAILURE_ORDER[event["kind"]], event["line"]))
    tasks = []
    for event in chosen:
        task = event.get("task")
        if event["kind"] in ("fatal", "failed_check") and task and task not in tasks:
            tasks.append(task)
    for event in chosen[:MAX_FAILURES]:
        for key in ("name", "text"):
            if isinstance(event.get(key), str):
                event[key] = event[key][:FAILURE_TEXT_LIMIT]
    return chosen[:MAX_FAILURES], tasks


def is_rescued_kind(event):
    """Tell whether an event is what Ansible prints for a task that failed."""
    if event["kind"] == "fatal":
        return True
    return event["kind"] == "error" and "Task failed" in event.get("text", "")


def doh_diagnostics(lines, start):
    """Return the status, header, body and Apache lines of a failed DoH request.

    The titles of the topics ("testhost: ...") stay, so that the lines of the
    request from the default source can be told from those of the source of the
    views test. The debug lines of the initialisation of the proxy workers are
    left out (DOH_NOISE).
    """
    found = []
    inside = False
    for line in lines[start:]:
        text = line.removeprefix(DIAGNOSE_PREFIX)
        if DOH_START in text:
            inside = True
        elif DOH_STOP in text:
            inside = False
        if not inside:
            continue
        if text.startswith("testhost:") or (
            DOH_LINE.search(text) and not DOH_NOISE.search(text)
        ):
            found.append(text[:DOH_LINE_LIMIT])
    return found[:MAX_DOH_LINES]


def host_diagnostics(lines, start):
    """Return the lines of the host state at a failed request.

    They run from the title of the banned addresses of fail2ban to the title of
    the Apache log: the listen queue, plain TCP, the firewall rules and the DoH
    of DNSDist on the loopback. Every line stays (cut at HOST_LINE_LIMIT), the
    empty ones go.
    """
    found = []
    inside = False
    for line in lines[start:]:
        text = line.removeprefix(DIAGNOSE_PREFIX)
        if HOST_START in text:
            inside = True
        elif HOST_STOP in text:
            inside = False
        if inside and text.strip():
            found.append(text[:HOST_LINE_LIMIT])
    return found[:MAX_HOST_LINES]


def module_lines(lines, start):
    """Return the module-check lines and the modules that httpd -M listed.

    The module-check line is the report of tasks/httpd.yml (packages with their
    vendor, the names of the modules, other output); the other lines are the
    output of httpd -M anywhere in the log, for example in the diagnostics. A
    module is listed once.
    """
    checks = []
    modules = []
    for line in lines[start:]:
        text = line.removeprefix(DIAGNOSE_PREFIX)
        if MODULE_CHECK in text:
            checks.append(text[text.index(MODULE_CHECK) :][:MODULE_LINE_LIMIT])
            continue
        found = APACHE_MODULE.search(text)
        if found and found.group(0) not in modules:
            modules.append(found.group(0))
    return checks[:MAX_MODULE_CHECKS], modules[:MAX_APACHE_MODULES]


def failure_messages(lines, start):
    """Return the msg, stderr and stdout lines that diagnose_acme prints last.

    tests/container_deploy.sh ends its diagnostics with the last 10 "msg",
    "stderr" and "stdout" values of the failed task, after the title
    FAILURE_TITLE. In a log of 300 lines or more they are far from the top of
    the JSON file, so they are copied to the summary: the prefix of the line
    ("##### acme-host: ") goes, every line is cut at MESSAGE_LINE_LIMIT.
    """
    found = []
    inside = False
    for line in lines[start:]:
        text = STAGE_PREFIX.sub("", line)
        if FAILURE_TITLE in text:
            inside = True
            continue
        if inside and text.strip():
            found.append(text[:MESSAGE_LINE_LIMIT])
    return found[-MAX_MESSAGES:]


def optional_summary(lines, start):
    """Return the keys of the summary that only some logs have.

    A key is only there when the log has something for it, in this order:
    host_diagnostics, doh_diagnostics, module_checks, apache_modules.
    """
    checks, modules = module_lines(lines, start)
    optional = {
        "host_diagnostics": host_diagnostics(lines, start),
        "doh_diagnostics": doh_diagnostics(lines, start),
        "module_checks": checks,
        "apache_modules": modules,
        "failure_messages": failure_messages(lines, start),
    }
    return {key: value for key, value in optional.items() if value}


def result_failed(meta):
    """Tell whether a result line of the header says that the job did not pass."""
    return any(
        key.lower().startswith("result")
        and str(value).strip().lower() not in PASSED_RESULTS
        for key, value in meta.items()
    )


def last_lines_summary(meta, lines, start, events, failures):
    """Return the end of the log, when the result says failure but nothing else.

    The job can fail for a reason that no event shows: a step after the
    deployment, a timeout, a check that does not print FAILED. The cause then
    stands at the end of the log, which a reader that truncates a big file
    never reaches, so the last task and the last lines are copied to the summary.
    """
    if failures or not result_failed(meta):
        return {}
    tasks = [e.get("name") for e in events if e["kind"] == "task"]
    tail = [line[:LAST_LINE_LIMIT] for line in lines[start:] if line.strip()]
    found = {"last_lines": tail[-MAX_LAST_LINES:]}
    if tasks:
        found = {"last_task": tasks[-1], **found}
    return found


def run_failed(counts, recaps):
    """Tell whether the run failed: a failed check or what the recaps count."""
    checks_failed = bool(counts.get("failed_check") or counts.get("failed_stage"))
    if recaps:
        # The recap counts the tasks that failed for good; a fatal line of a
        # task that was rescued or ignored is not a failure
        return checks_failed or any(
            e.get("failed", 0) or e.get("unreachable", 0) for e in recaps
        )
    return checks_failed or bool(counts.get("fatal"))


def convert(text, source=""):
    """Return the JSON document of one masked text log."""
    lines = text.splitlines()
    meta, start = parse_header(lines)
    sections, events = split_log(lines, start)
    kept = [s for s in sections if not s["title"].startswith("Excerpt")]
    dropped = [s["title"] for s in sections if s["title"].startswith("Excerpt")]
    counts = Counter(event["kind"] for event in events)
    recaps = [e for e in events if e["kind"] == "recap"]
    failed = run_failed(counts, recaps)
    failures, failed_tasks = collect_failures(events)
    rescued_failures = 0
    if recaps and not failed:
        rescued_failures = counts.get("fatal", 0)
        failures = [e for e in failures if not is_rescued_kind(e)]
        failed_tasks = []
    return {
        "source": source,
        "meta": meta,
        "summary": {
            "failed": failed,
            "failed_tasks": failed_tasks,
            **optional_summary(lines, start),
            **last_lines_summary(meta, lines, start, events, failures),
            "failures": failures,
            "events": counts,
            "lines": len(lines),
            "dropped_sections": dropped,
            "rescued_failures": rescued_failures,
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
