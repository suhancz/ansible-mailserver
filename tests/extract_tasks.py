#!/usr/bin/env python3
"""Pull single tasks out of a task file of the role, for the tests.

Usage: extract_tasks.py TASK_FILE OUT_FILE SPEC [SPEC ...]

A SPEC is the name of a task, optionally followed by operations that are
separated by "::". A name that starts with "~" matches the start of a task
name (for names with a template), any other name must match exactly. Tasks
inside blocks are found too. The output keeps the order of the specs.

Operations:
  debug=ARG       replace the module by debug, which prints the value of the
                  module argument ARG
  fact=KEY:VAR    replace the task by set_fact, VAR gets the value of the task
                  keyword KEY (for example failed_when)
  reg=VAR         register the result in VAR
  arg=KEY=VALUE   set a module argument
  sub=OLD=>NEW    replace the text OLD by NEW in the task
  keep=KEY[,KEY]  keep the module arguments owner and group (the only keys
                  that are allowed), for a test that checks the owner of a
                  file; the users and groups must exist in the container

The keywords owner, group, no_log, become and become_user are removed: the
tests run as root in a container and their data is no secret.
"""

import copy
import json
import sys

import yaml

KEYWORDS = {
    "name",
    "when",
    "loop",
    "loop_control",
    "with_items",
    "register",
    "notify",
    "vars",
    "tags",
    "become",
    "become_user",
    "changed_when",
    "failed_when",
    "check_mode",
    "no_log",
    "args",
    "environment",
    "ignore_errors",
    "delegate_to",
    "until",
    "retries",
    "delay",
    "diff",
    "run_once",
}
DROPPED = {"owner", "group", "no_log", "become", "become_user"}


def iter_tasks(tasks):
    """Yield every task, the tasks of blocks included."""
    for task in tasks or []:
        if not isinstance(task, dict):
            continue
        if "block" in task:
            for part in ("block", "rescue", "always"):
                yield from iter_tasks(task.get(part))
        else:
            yield task


def find(tasks, name):
    """Return the task with the name, or the one that starts with it."""
    prefix = name.startswith("~")
    wanted = name[1:] if prefix else name
    for task in iter_tasks(tasks):
        task_name = str(task.get("name", ""))
        if task_name.startswith(wanted) if prefix else task_name == wanted:
            return task
    raise SystemExit("no task named " + repr(name))


def module_key(task):
    """Return the key of the module of a task."""
    for key in task:
        if key not in KEYWORDS:
            return key
    raise SystemExit("task without a module: " + str(task.get("name")))


def clean(task, keep=frozenset()):
    """Remove the keywords that need users or privilege escalation."""
    dropped = DROPPED - keep
    task = {k: v for k, v in task.items() if k not in dropped}
    module = module_key(task)
    if isinstance(task[module], dict):
        task[module] = {k: v for k, v in task[module].items() if k not in dropped}
    return task


def operate(task, operation):
    """Apply one operation to a task."""
    kind, _, value = operation.partition("=")
    module = module_key(task)
    if kind == "reg":
        task["register"] = value
    elif kind == "arg":
        key, _, text = value.partition("=")
        task[module][key] = text
    elif kind == "sub":
        old, _, new = value.partition("=>")
        task = json.loads(json.dumps(task).replace(old, new))
    elif kind == "debug":
        message = task[module][value]
        skipped = (
            module,
            "args",
            "notify",
            "changed_when",
            "failed_when",
            "check_mode",
        )
        task = {k: v for k, v in task.items() if k not in skipped}
        task["ansible.builtin.debug"] = {"msg": message}
    elif kind == "fact":
        keyword, _, variable = value.partition(":")
        task = {
            "name": task.get("name", variable),
            "ansible.builtin.set_fact": {variable: "{{ " + str(task[keyword]) + " }}"},
        }
    else:
        raise SystemExit("unknown operation " + repr(operation))
    return task


def main(argv):
    """Write the tasks of the specs to the output file."""
    if len(argv) < 4:
        raise SystemExit(__doc__)
    source, target, specs = argv[1], argv[2], argv[3:]
    with open(source, encoding="utf-8") as stream:
        tasks = yaml.safe_load(stream)
    result = []
    for spec in specs:
        name, *operations = spec.split("::")
        keep = set()
        for operation in operations:
            if operation.startswith("keep="):
                keep.update(operation[len("keep=") :].split(","))
        if not keep <= {"owner", "group"}:
            raise SystemExit("keep takes owner and group only: " + spec)
        operations = [op for op in operations if not op.startswith("keep=")]
        task = clean(copy.deepcopy(find(tasks, name)), frozenset(keep))
        for operation in operations:
            task = operate(task, operation)
        result.append(task)
    with open(target, "w", encoding="utf-8") as stream:
        yaml.safe_dump(
            result, stream, sort_keys=False, width=100000, allow_unicode=True
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
