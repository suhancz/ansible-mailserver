#!/bin/bash
# Fresh host check of the legacy rules (owner rule of 2026-11-30): on a clean
# host no old service exists, so the detections horde_legacy
# (tasks/kolab/detect_legacy_horde.yml) and postfixadmin_legacy
# (tasks/wireguard/detect_legacy_postfixadmin.yml) are false and nothing that
# depends on them was made. The facts are gone when the deployment ends, so the
# script checks the inputs of the detections and what the facts decide.
# Run it on the runner after tests/container_deploy.sh, from the root of the
# repository; the container is testhost. Temporary: removed with the upgrade
# test (todo/upgrade-test.md).
set -uo pipefail

name="${1:-testhost}"
vars_file=tests/extra_vars.yml
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
failed=0

# The command runs in the container; any output of it is a failure
expect_empty() {
	local label="$1" out
	out="$(docker exec "${name}" bash -c "$2" 2>&1 | head -n 10)"
	if [ -z "${out}" ]; then
		echo "##### fresh-check: ok ${label}"
	else
		echo "##### fresh-check: FAILED ${label}: ${out//$'\n'/ | }"
		failed=1
	fi
}

# The address of an old service answers without a redirect to the new one
expect_no_redirect() {
	local label="$1" host="$2" out
	out="$(docker exec "${name}" curl -sk -o /dev/null \
		-w '%{redirect_url}' --resolve "${host}:443:127.0.0.1" \
		"https://${host}/" 2>&1)"
	if grep -Eqi 'kolab-webadmin|horde' <<<"${out}"; then
		echo "##### fresh-check: FAILED ${label}: redirects to ${out}"
		failed=1
	else
		echo "##### fresh-check: ok ${label}"
	fi
}

# The inputs of the two detections
expect_empty 'no /var/www/horde' 'ls -d /var/www/horde 2>/dev/null'
expect_empty 'no /var/www/postfixadmin' 'ls -d /var/www/postfixadmin 2>/dev/null'
expect_empty 'no Apache config with horde in its name' \
	'find /etc/httpd/conf.d -iname "*horde*"'

# What postfixadmin_legacy decides: the two redirect configs and the record
expect_empty 'no Apache config with postfixadmin in its name' \
	'find /etc/httpd/conf.d -iname "*postfixadmin*"'
expect_empty "no A record postfixadmin.vpn.${domain}" \
	"dig @127.0.0.1 -p 5300 +short +time=3 +tries=1 A postfixadmin.vpn.${domain}"

# What a client sees
expect_no_redirect "postfixadmin.${domain} has no redirect" "postfixadmin.${domain}"
expect_no_redirect "horde.${domain} has no redirect" "horde.${domain}"

if [ "${failed}" -ne 0 ]; then
	echo '##### fresh-check: FAILED'
	exit 1
fi
echo '##### fresh-check: passed'
