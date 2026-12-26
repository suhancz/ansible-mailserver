#!/usr/bin/env bash
# Prints the failure lines of a log, with their context, as one section of
# result/full.log. The log is read from the standard input, so any source
# works: the whole journal of a unit, a log file, the output of a test.
#
#   docker exec testhost journalctl -u mailserver-converge --no-pager -o cat |
#     bash tests/print_failures.sh 'failed tasks of the converge run' 20
#
# Why: the jobs keep only the last lines of a journal, and the lines of a
# failure that was recovered (an Ansible task in a rescue block, a service that
# was restarted, a command that was tried again) are further back. They are
# found by these patterns: Ansible fatal lines, which are also printed for a
# task that a rescue block recovers, and failed handlers; Python tracebacks;
# ERROR lines; systemd units that failed to start or exited with a status.
#
# tests/ci_log_to_json.py turns the lines of the log into events and counts
# them, so the copies printed here are changed (fatal: [ becomes
# FATAL-RESULT [, TASK [ becomes TASK-BEFORE [, ERROR becomes ERR, and so
# on): the events of the run itself stay the only ones.
#
# Arguments: the title of the section, and the number of lines of context
# before and after each match (default 12). Always exits with 0.
set -Eeuo pipefail

title="${1:?usage: print_failures.sh TITLE [CONTEXT_LINES]}"
context="${2:-12}"
pattern='fatal: \[|FAILED! =>|Traceback \(most recent call last\)|\[ERROR\]|^ERROR|^FAIL(ED)?[: ]|: FAILED |Failed to start|Failed with result|code=exited, status=[1-9]|code=killed'

echo "=== ${title} ==="
{ grep -B"${context}" -A"${context}" -E -e "${pattern}" || true; } |
	sed \
		-e 's/fatal: \[/FATAL-RESULT [/g' \
		-e 's/TASK \[/TASK-BEFORE [/g' \
		-e 's/ERROR/ERR/g' \
		-e 's/Error:/Error :/g' \
		-e 's/ : ok=/ : ok =/g' \
		-e 's/^##### /#### /' \
		-e 's/FAILED for resource:/FAILED-for-resource:/g' \
		-e 's/systemd state:/systemd-state:/g' |
	cut -c1-2000
