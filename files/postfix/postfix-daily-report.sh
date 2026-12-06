#!/bin/bash
# Mails the pflogsumm report of yesterday, if there is anything to report.
# Usage: postfix-daily-report RECIPIENT
set -euo pipefail
recipient="${1:?usage: postfix-daily-report RECIPIENT}"
report="$(mktemp)"
trap 'rm -f "$report"' EXIT
/usr/sbin/pflogsumm -d yesterday /var/log/maillog --problems-first --rej-add-from --verbose-msg-detail -q >"$report"
[ -s "$report" ] || exit 0
mail -s "[$(hostname -s)] Postfix daily report" "$recipient" <"$report"
