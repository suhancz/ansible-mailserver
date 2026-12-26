#!/usr/bin/env bash
# Diagnostics of a failed certificate request: what each DNS hop and Boulder
# say about the _acme-challenge names that lego asked for. The tests of the
# certificate run it after a failure; every line starts with "##### acme-diag:"
# so that the excerpt of the report shows it. It changes nothing and never
# fails. Usage: tests/acme_diagnostics.sh [container] (default testhost).
set -u
container="${1:-testhost}"

say() {
	sed 's/^/##### acme-diag: /'
}

in_container() {
	docker exec "${container}" "$@" 2>&1 | cut -c 1-300 | say || true
}

names="$(docker exec "${container}" journalctl -u mailserver-converge \
	--no-pager -o cat 2>/dev/null |
	grep -o '\[[^]]*\] acme: Trying to solve DNS-01' |
	sed -e 's/^\[//' -e 's/\].*//' -e 's/^[*][.]//' | sort -u)"
address="$(docker inspect -f \
	'{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' \
	"${container}" 2>/dev/null | cut -d' ' -f1)"
address="${address:-127.0.0.1}"
{
	echo "the container ${container} has the address ${address}"
	echo 'the names that lego asked for:'
	echo "${names:-none found in the journal}"
} | say

# The authoritative server (5300), the recursor (5301) and DNSDist (53): the
# first hop with a different answer is the one that is wrong. +comments shows
# the status and the extended DNS error.
while read -r name; do
	[ -n "${name}" ] || continue
	challenge="_acme-challenge.${name}"
	while read -r host port label; do
		echo "${challenge} TXT at ${label} (${host}:${port})" | say
		in_container dig +noall +comments +answer +time=3 +tries=1 \
			"@${host}" -p "${port}" TXT "${challenge}"
	done <<EOF
127.0.0.1 5300 authoritative
127.0.0.1 5301 recursor
${address} 53 dnsdist
EOF
done <<<"${names}"

echo 'the settings of the recursor (cache and DNSSEC)' | say
in_container sh -c "grep -rn -E 'max_negative_ttl|max_cache_ttl|packetcache|negative_trustanchors|validation' /etc/pdns-recursor /etc/pdns 2>/dev/null | head -n 30"
echo 'the caches of the recursor' | say
in_container sh -c "rec_control get-all 2>/dev/null | grep -E 'cache-(hits|misses|entries)|negcache' | head -n 20"
for unit in dnsdist pdns-recursor pdns; do
	echo "the last lines of the journal of ${unit}" | say
	in_container journalctl -u "${unit}" --no-pager -n 25 -o cat
done

echo "the time of these diagnostics: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | say
echo 'lego: the DNS-01 steps with their times (last 80)' | say
docker exec "${container}" journalctl -u mailserver-converge --no-pager \
	-o short-iso 2>/dev/null |
	grep -E '\[(INFO|WARN)\] |Could not obtain' |
	tail -n 80 | cut -c 1-300 | say || true

# The resolver that the validators of Boulder ask (Unbound, tests/boulder-resolver):
# its log shows which names Boulder asked and which answers it got
echo 'Boulder: the log of the resolver of the validators (last 60)' | say
docker logs --tail 60 boulder-resolver 2>&1 | cut -c 1-300 | say || true
# The validation results of Boulder are long JSON lines: whole, they name the
# error and the resolver that answered, so they are not cut short. The other
# lines stay at 300 characters.
echo 'Boulder: validation results (whole lines, last 12)' | say
docker logs boulder-run 2>&1 | grep 'Validation result JSON=' |
	tail -n 12 | cut -c 1-3000 | say || true
echo 'Boulder: other lines about the challenge names and DNS problems (last 80)' | say
docker logs boulder-run 2>&1 | grep -v 'Validation result JSON=' |
	grep -i -E 'acme-challenge|dns problem|incorrect txt|negative cache|rva|remote' |
	grep -v 'Starting service' |
	tail -n 80 | cut -c 1-300 | say || true
exit 0
