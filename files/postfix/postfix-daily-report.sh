#!/bin/bash
# Mails the pflogsumm report of yesterday through the local Postfix
# (sendmail), if there is anything to report. The recipient is BASE_ADDRESS
# with the address extension +postfix.
# Usage: postfix-daily-report BASE_ADDRESS
set -euo pipefail
base="${1:?usage: postfix-daily-report BASE_ADDRESS}"
recipient="${base%@*}+postfix@${base#*@}"
sender="root@$(postconf -xh myorigin)"
report="$(mktemp)"
message="$(mktemp)"
trap 'rm -f "$report" "$message"' EXIT
/usr/sbin/pflogsumm -d yesterday /var/log/maillog --problems-first --rej-add-from --verbose-msg-detail -q >"$report"
[ -s "$report" ] || exit 0
printf 'From: %s\nTo: %s\nSubject: [%s] Postfix daily report\nAuto-Submitted: auto-generated\nContent-Type: text/plain; charset=UTF-8\n\n' "$sender" "$recipient" "$(hostname -s)" >"$message"
cat "$report" >>"$message"
/usr/sbin/sendmail -t -f "$sender" <"$message"
