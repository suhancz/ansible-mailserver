#!/bin/bash
# Mails the status and the journal of a failed systemd unit.
# Usage: mailserver-notify-failure UNIT RECIPIENT
# Started by mailserver-notify-failure@UNIT.service, which a job names in
# OnFailure=.
set -euo pipefail
unit="${1:?usage: mailserver-notify-failure UNIT RECIPIENT}"
recipient="${2:?usage: mailserver-notify-failure UNIT RECIPIENT}"
report="$(mktemp)"
trap 'rm -f "$report"' EXIT
printf 'Unit %s failed on %s at %s.\n\n' "$unit" "$(hostname -f)" "$(date -R)" >"$report"
systemctl status --full --no-pager "$unit" >>"$report" 2>&1 || true
printf '\nLast 100 lines of the journal of the unit:\n' >>"$report"
journalctl --no-pager -n 100 -u "$unit" >>"$report" 2>&1 || true
mail -s "[$(hostname -s)] $unit failed" "$recipient" <"$report"
