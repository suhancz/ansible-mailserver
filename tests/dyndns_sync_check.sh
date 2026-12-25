#!/bin/bash
# Runs inside the container of tests/container_deploy.sh (full mode) and checks
# dyndns-sync (templates/dyndns/dyndns-sync.sh.j2) after the deploy: the result
# of the first run, the two Apache includes and the address list, and then a
# record that is added to a dyndns zone and read by a second run. Every line of
# the output is "ok <what>" or "fail <what>: <why>"; the caller turns them into
# events of the log.
#   dyndns_sync_check.sh DOMAIN ADMIN ADMIN_INCLUDE ALL_INCLUDE ADDRESS_LIST
set -u

domain="$1" admin="$2" admin_inc="$3" all_inc="$4" list="$5"

ok() { echo "ok $1"; }
bad() { echo "fail $1: $2"; }
result() { systemctl show -p Result --value dyndns-sync.service; }
state() { systemctl show -p Result,ExecMainStatus dyndns-sync.service | tr '\n' ' '; }

if [ "$(result)" = success ]; then
	ok 'the first run of dyndns-sync.service succeeded'
else
	bad service "the first run: $(state)"
fi
for f in "${admin_inc}" "${all_inc}"; do
	if grep -q '^# Managed by dyndns-sync' "${f}" 2>/dev/null; then
		ok "${f} is written"
	else
		bad include "${f} is missing or has no header"
	fi
done

# The address list is written only when DoH is on and limited
exempt=false
if grep -q '^exempt_doh="true"' /usr/local/sbin/dyndns-sync; then
	exempt=true
	if [ "$(stat -c '%G %a' "${list}" 2>/dev/null)" = 'dnsdist 640' ]; then
		ok "${list} is written, group dnsdist, mode 640"
	else
		bad address-list "${list}: $(stat -c '%U:%G %a' "${list}" 2>&1)"
	fi
fi

# A zone of another user than the admin, if there is one
domain_re="${domain//./[.]}"
admin_zone="${admin}.dyndns.${domain}"
zone="$(pdnsutil list-all-zones | sed 's/[.]$//' |
	grep -E "^[a-z0-9_-]+[.]dyndns[.]${domain_re}\$" |
	grep -vxF "${admin_zone}" | head -n 1)"
other=true
if [ -z "${zone}" ]; then
	zone="${admin_zone}"
	other=false
fi
record="ci-sync-test.${zone}"
if pdnsutil replace-rrset "${zone}" "${record}." A 60 192.0.2.77 >/dev/null 2>&1; then
	ok "the record ${record} is added"
else
	bad record "pdnsutil could not add ${record} to ${zone}"
fi

timeout 120 systemctl start dyndns-sync.service
if [ "$(result)" = success ]; then
	ok 'the second run of dyndns-sync.service succeeded'
else
	bad service "the second run: $(state)"
fi
if grep -qxF "Require forward-dns ${record}" "${all_inc}"; then
	ok 'the record is in the include of every zone'
else
	bad include-all "no Require line for ${record} in ${all_inc}"
fi
if [ "${other}" = true ]; then
	if grep -qF "${record}" "${admin_inc}"; then
		bad include-admin "${record} of another user is in ${admin_inc}"
	else
		ok 'the record of another user is not in the include of the admin'
	fi
elif grep -qxF "Require forward-dns ${record}" "${admin_inc}"; then
	ok 'the record of the admin is in the include of the admin'
else
	bad include-admin "no Require line for ${record} in ${admin_inc}"
fi
if [ "${exempt}" = true ]; then
	if grep -qxF 192.0.2.77 "${list}"; then
		ok 'the address of the record is in the address list'
	else
		bad address-list "192.0.2.77 is not in ${list}"
	fi
fi
if systemctl is-active --quiet httpd; then
	ok 'Apache runs after the reload'
else
	bad httpd 'Apache is not active after dyndns-sync'
fi

pdnsutil delete-rrset "${zone}" "${record}." A >/dev/null 2>&1 || true
