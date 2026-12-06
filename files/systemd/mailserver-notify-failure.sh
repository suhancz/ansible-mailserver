#!/bin/bash
# Mails the status and the journal of a failed systemd unit through the local
# Postfix (sendmail).
# Usage: mailserver-notify-failure UNIT RECIPIENT
# Started by mailserver-notify-failure@UNIT.service, which a job names in
# OnFailure=.
set -euo pipefail
unit="${1:?usage: mailserver-notify-failure UNIT RECIPIENT}"
recipient="${2:?usage: mailserver-notify-failure UNIT RECIPIENT}"
sender="root@$(postconf -xh myorigin)"
message="$(mktemp)"
trap 'rm -f "$message"' EXIT
printf 'From: %s\nTo: %s\nSubject: [%s] %s failed\nAuto-Submitted: auto-generated\nContent-Type: text/plain; charset=UTF-8\n\n' "$sender" "$recipient" "$(hostname -s)" "$unit" >"$message"
printf 'Unit %s failed on %s at %s.\n\n' "$unit" "$(hostname -f)" "$(date -R)" >>"$message"
systemctl status --full --no-pager "$unit" >>"$message" 2>&1 || true
printf '\nLast 100 lines of the journal of the unit:\n' >>"$message"
journalctl --no-pager -n 100 -u "$unit" >>"$message" 2>&1 || true
/usr/sbin/sendmail -t -f "$sender" <"$message"
