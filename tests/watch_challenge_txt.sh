#!/usr/bin/env bash
# Print every change of the answer of the authoritative server (127.0.0.1:5300)
# for the TXT records of the challenge names, with the time. Usage:
#   watch_challenge_txt.sh NAME...
# It shows when lego writes the challenge records and when it removes them, and
# whether a name has a TXT record of its own or only the CNAME of the zone (the
# wildcard CNAME to the zone name, which leads to the SPF record of the zone).
# Only the authoritative server is asked: a question to the recursor or to
# DNSDist would put the answer into their caches and change what the
# validators of Boulder see.
set -u

declare -A last
while true; do
	if command -v dig >/dev/null 2>&1; then
		for name in "$@"; do
			now="$(timeout 3 dig @127.0.0.1 -p 5300 +time=1 +tries=1 +noall +comments +answer \
				TXT "${name}" 2>&1 | grep -E 'status:|CNAME|TXT|timed out' |
				sed 's/^;; ->>HEADER<<- opcode: QUERY, //' | cut -c 1-200 |
				tr '\n' '|')"
			if [ "${last[${name}]-unset}" != "${now}" ]; then
				last["${name}"]="${now}"
				printf '%s %s %s\n' "$(date +%H:%M:%S)" "${name}" "${now}"
			fi
		done
	fi
	sleep 1
done
