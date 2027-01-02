#!/bin/bash
# Integration test of the DynDNS login, started by
# .github/workflows/tests-sssd.yml after the SSSD tests, in the same container:
# the directory server, SSSD and the users alice and bob of
# tests/sssd_integration.sh are there, and a real PowerDNS runs in the network
# of the container (API on 127.0.0.1:8081). The real task files
# tasks/dns/dyndns_endpoint.yml and tasks/ldap/dyndns_account.yml, the real
# virtual host template templates/httpd/dyndns-le-ssl.conf.j2 and the real PAM
# services files/pam/httpd-dyndns and files/pam/httpd-sssd are used (through
# tests/dyndns_integration.yml). Apache checks the login through
# mod_authnz_pam, SSSD and LDAP, also for the generic account dyndns, which is
# an LDAP account that SSSD refuses in every PAM service but httpd-dyndns, and
# files/dyndns/dynamic_update.php changes the records through the API. A failed
# check shows what changed under the endpoint: PowerDNS (the image is built
# from its master branch), Apache and its PAM module, SSSD or PHP. All
# passwords here are test data.
set -u
export ANSIBLE_ROLES_PATH=/roles
export ANSIBLE_NOCOLOR=1
export PATH="${PATH}:/usr/local/bin"
export LDAPTLS_REQCERT=never
export DM_PASSWORD='Dm-test-password-1'
export PDNS_API_KEY=ci-dyndns-key
export DYNDNS_GENERIC_PASSWORD='Generic-zone-Pw-1-5nD!'
repo=/roles/ansible_mailserver
domain=example.test
base='dc=example,dc=test'
dm_password="${DM_PASSWORD}"
api=http://127.0.0.1:8081/api/v1/servers/localhost
site="dyndns.${domain}"
# The directory server refuses a password that holds the name of its user
alice_password='Ann-zone-Pw-1-4tR!'
bob_password='Ben-zone-Pw-1-8mK!'
generic_password="${DYNDNS_GENERIC_PASSWORD}"
generic_zone="dyndns.${domain}"
alice_zone="alice.dyndns.${domain}"
bob_zone="bob.dyndns.${domain}"
alice_host="laptop.${alice_zone}"
update='dynamic_update.php?'
failures=0

step() { printf '\n##### %s\n' "$*"; }
must() {
	"$@" || {
		echo "FATAL: $*"
		exit 2
	}
}
check() {
	local name="$1"
	shift
	if "$@" >/tmp/check.out 2>&1; then
		echo "ok: ${name}"
	else
		echo "FAIL: ${name}"
		sed 's/^/    /' /tmp/check.out
		failures=$((failures + 1))
	fi
}
must_fail() { ! "$@"; }
wait_for() {
	local tries="$1"
	shift
	for _ in $(seq 1 "${tries}"); do
		if "$@" >/dev/null 2>&1; then
			return 0
		fi
		sleep 2
	done
	"$@"
}
run_play() {
	ansible-playbook -v -i localhost, -c local \
		-e ansible_python_interpreter=/usr/bin/python3.12 \
		"${repo}/tests/dyndns_integration.yml" >"/tmp/play-dyndns-$1.log" 2>&1
	local rc=$?
	tail -n 40 "/tmp/play-dyndns-$1.log"
	return "${rc}"
}
# A second run must change nothing; when it does, name the tasks that did
recap_unchanged() {
	local log="/tmp/play-dyndns-$1.log"
	if grep -Eq 'changed=0 +unreachable=0 +failed=0' "${log}"; then
		return 0
	fi
	echo "Tasks of run $1 that reported a change:"
	awk '/^TASK \[/ { task = $0 } /^changed: / { print task; print "    " $0 }' "${log}"
	echo "Recap of run $1:"
	grep -E 'ok=[0-9]+ +changed=' "${log}"
	return 1
}

# The API of PowerDNS
pdns() { curl -sS -H "X-API-Key: ${PDNS_API_KEY}" "$@"; }
pdns_up() { [ "$(pdns -o /dev/null -w '%{http_code}' "${api}")" = 200 ]; }
create_zone() {
	[ "$(pdns -o /dev/null -w '%{http_code}' -X POST \
		-H 'Content-Type: application/json' \
		-d "$(printf '{"name": "%s.", "kind": "Native", "nameservers": ["ns.%s."]}' \
			"$1" "${domain}")" "${api}/zones")" = 201 ]
}
delete_zone() {
	[ "$(pdns -o /dev/null -w '%{http_code}' -X DELETE "${api}/zones/${1}.")" = 204 ]
}
# The contents of one record set: the zone, the name and the type
record_contents() {
	pdns "${api}/zones/${1}." >/tmp/zone.json || return 1
	python3.12 -c '
import json, sys
name, rtype = sys.argv[1:3]
for rrset in json.load(open("/tmp/zone.json")).get("rrsets", []):
    if rrset["name"] == name and rrset["type"] == rtype:
        for record in rrset["records"]:
            print(record["content"])
' "${2}." "${3}"
}
record_is() { [ "$(record_contents "$1" "$2" "$3")" = "$4" ]; }
no_record() { [ -z "$(record_contents "$1" "$2" "$3")" ]; }

# The login: the password of a user in LDAP, set by the directory manager
set_password() {
	LDAPTLS_REQCERT=never ldappasswd -x -H ldap://127.0.0.1 -ZZ \
		-D 'cn=Directory Manager' \
		-w "${dm_password}" -s "$2" "uid=$1,ou=people,${base}"
}
# One request to the endpoint: the user, the password and the path with the
# query. The answer is the body, then a line with the HTTP status.
request() {
	curl -sk --resolve "${site}:443:127.0.0.1" -L -u "$1:$2" \
		-w 'http=%{http_code}\n' "https://${site}/${3}"
}
answer() { request "$@" | head -n 1; }
code() { request "$@" | sed -n 's/^http=//p' | tail -n 1; }
expect_answer() {
	local want="$1"
	shift
	[ "$(answer "$@")" = "${want}" ]
}
expect_code() {
	local want="$1"
	shift
	[ "$(code "$@")" = "${want}" ]
}
expect_anonymous() {
	[ "$(curl -sk --resolve "${site}:443:127.0.0.1" -o /dev/null \
		-w '%{http_code}' \
		"https://${site}/${update}hostname=${alice_host}&myip=192.0.2.10")" = "$1" ]
}
# The test virtual host that logs in with httpd-sssd, the PAM service of
# WebDAV: the user, the password and the wanted HTTP status
pamcheck_code() {
	[ "$(curl -sk --resolve "pamcheck.${domain}:443:127.0.0.1" -o /dev/null \
		-w '%{http_code}' -u "$1:$2" "https://pamcheck.${domain}/")" = "$3" ]
}
settings_owner() {
	[ "$(stat -c '%U:%G %a' /etc/dyndns/settings.json)" = 'root:apache 640' ]
}
dyndns_shell() {
	[ "$(getent passwd dyndns | cut -d: -f7)" = /sbin/nologin ]
}

step 'Install the packages'
must dnf -y -q install httpd mod_ssl mod_authnz_pam php php-json curl openssl
must python3.12 -m pip install --quiet cryptography
must mkdir -p /var/run/apache2

step 'Wait for PowerDNS and create the zones'
must wait_for 30 pdns_up
check 'The generic zone is created' create_zone "${generic_zone}"
check 'The zone of alice is created' create_zone "${alice_zone}"
check 'The zone of bob is created' create_zone "${bob_zone}"

step 'Set up the endpoint and the generic account with the files of the role'
must run_play 1
must systemctl enable --now php-fpm
must systemctl restart httpd
must systemctl restart sssd
check 'Apache accepts the configuration' apachectl configtest
check 'The settings file belongs to root and the group apache, mode 640' \
	settings_owner
check 'Nobody else reads the settings file with the API key' \
	must_fail runuser -u nobody -- cat /etc/dyndns/settings.json
check 'The update script has no syntax error' \
	php -l /var/www/dyndns/dynamic_update.php

step 'Set the passwords of the users in LDAP'
must set_password alice "${alice_password}"
must set_password bob "${bob_password}"
must sss_cache -E
check 'SSSD resolves alice' wait_for 30 getent passwd alice
check 'SSSD resolves bob' wait_for 30 getent passwd bob
check 'SSSD resolves the generic account dyndns' wait_for 30 getent passwd dyndns
check 'The generic account has no shell' dyndns_shell

step 'Check the login'
query="${update}hostname=${alice_host}&myip=192.0.2.10"
check 'No credentials: 401' expect_anonymous 401
check 'A wrong password: 401' \
	expect_code 401 alice 'Wrong-password-1' "${query}"
check 'An unknown user: 401' \
	expect_code 401 nosuchuser "${alice_password}" "${query}"
check 'The generic account dyndns refuses the password of alice: 401' \
	expect_code 401 dyndns "${alice_password}" "${query}"
check 'The password of the generic account does not log in as alice: 401' \
	expect_code 401 alice "${generic_password}" "${query}"
check 'The password of bob does not log in as alice: 401' \
	expect_code 401 alice "${bob_password}" "${query}"
check 'The refused logins wrote no record' \
	no_record "${alice_zone}" "${alice_host}" A

step 'Check the updates in the zone of the user'
query="${update}hostname=${alice_host}"
check 'Alice sets an IPv4 address' \
	expect_answer 'good 192.0.2.10' alice "${alice_password}" \
	"${query}&myip=192.0.2.10"
check 'PowerDNS has the address' \
	record_is "${alice_zone}" "${alice_host}" A 192.0.2.10
check 'The same address again changes nothing' \
	expect_answer 'nochg 192.0.2.10' alice "${alice_password}" \
	"${query}&myip=192.0.2.10"
check 'A new address replaces the old one' \
	expect_answer 'good 192.0.2.11' alice "${alice_password}" \
	"${query}&myip=192.0.2.11"
check 'PowerDNS has only the new address' \
	record_is "${alice_zone}" "${alice_host}" A 192.0.2.11
check 'Alice sets an IPv6 address in a long form' \
	expect_answer 'good 2001:db8::10' alice "${alice_password}" \
	"${query}&myip=2001:db8:0:0:0:0:0:10"
check 'PowerDNS has the IPv6 address in the short form' \
	record_is "${alice_zone}" "${alice_host}" AAAA 2001:db8::10
check 'The same IPv6 address in the short form changes nothing' \
	expect_answer 'nochg 2001:db8::10' alice "${alice_password}" \
	"${query}&myip=2001:db8::10"
check 'The IPv4 record is still there after the IPv6 update' \
	record_is "${alice_zone}" "${alice_host}" A 192.0.2.11
check 'myip=auto takes the address of the client' \
	expect_answer 'good 127.0.0.1' alice "${alice_password}" \
	"${update}hostname=auto.${alice_zone}&myip=auto"
check 'The root of the site is redirected to the script and still logs in' \
	expect_answer 'nochg 192.0.2.11' alice "${alice_password}" \
	"?hostname=${alice_host}&myip=192.0.2.11"
check 'The name of the zone itself is allowed' \
	expect_answer 'good 192.0.2.12' alice "${alice_password}" \
	"${update}hostname=${alice_zone}&myip=192.0.2.12"

step 'Check what a user may not change'
check 'Alice cannot change a name in the zone of bob' \
	expect_answer notfqdn alice "${alice_password}" \
	"${update}hostname=pc.${bob_zone}&myip=192.0.2.20"
check 'Nothing was written in the zone of bob' \
	no_record "${bob_zone}" "pc.${bob_zone}" A
check 'Alice cannot change a name outside of the zones' \
	expect_answer notfqdn alice "${alice_password}" \
	"${update}hostname=www.${domain}&myip=192.0.2.21"
check 'A name that only ends like the zone is refused' \
	expect_answer notfqdn alice "${alice_password}" \
	"${update}hostname=xalice.dyndns.${domain}&myip=192.0.2.22"
check 'A name with an underscore is refused' \
	expect_answer notfqdn alice "${alice_password}" \
	"${update}hostname=bad_name.${alice_zone}&myip=192.0.2.23"
check 'An invalid address is refused' \
	expect_answer badip alice "${alice_password}" \
	"${update}hostname=badip.${alice_zone}&myip=999.1.1.1"
check 'The invalid address wrote no record' \
	no_record "${alice_zone}" "badip.${alice_zone}" A
check 'Bob changes a name in his own zone' \
	expect_answer 'good 192.0.2.30' bob "${bob_password}" \
	"${update}hostname=pc.${bob_zone}&myip=192.0.2.30"
check 'Bob cannot change a name in the zone of alice' \
	expect_answer notfqdn bob "${bob_password}" \
	"${update}hostname=${alice_host}&myip=192.0.2.99"
check 'The record of alice was not changed by bob' \
	record_is "${alice_zone}" "${alice_host}" A 192.0.2.11
check 'The zone of bob is deleted' delete_zone "${bob_zone}"
check 'Bob gets nohost without a zone' \
	expect_answer nohost bob "${bob_password}" \
	"${update}hostname=pc.${bob_zone}&myip=192.0.2.31"

step 'Check the generic account dyndns at the endpoint'
check 'The generic account changes a name in the generic zone' \
	expect_answer 'good 192.0.2.40' dyndns "${generic_password}" \
	"${update}hostname=pc1.${generic_zone}&myip=192.0.2.40"
check 'PowerDNS has the address in the generic zone' \
	record_is "${generic_zone}" "pc1.${generic_zone}" A 192.0.2.40
check 'The generic account cannot change a name in the zone of alice' \
	expect_answer notfqdn dyndns "${generic_password}" \
	"${update}hostname=${alice_host}&myip=192.0.2.41"
check 'The generic account cannot change a name two labels deep' \
	expect_answer notfqdn dyndns "${generic_password}" \
	"${update}hostname=a.b.${generic_zone}&myip=192.0.2.42"
check 'Alice cannot change a name in the generic zone' \
	expect_answer notfqdn alice "${alice_password}" \
	"${update}hostname=pc2.${generic_zone}&myip=192.0.2.43"
check 'The record of alice was not changed by the generic account' \
	record_is "${alice_zone}" "${alice_host}" A 192.0.2.11

step 'Check that the generic account has no other access'
check 'Alice logs in through the PAM service of WebDAV (httpd-sssd)' \
	pamcheck_code alice "${alice_password}" 200
check 'The generic account is refused by the PAM service of WebDAV' \
	pamcheck_code dyndns "${generic_password}" 401
# root is not in LDAP and the service has only pam_sss, so even the Linux
# password of root must not log in
root_refused() {
	echo 'root:RootTest-9f3k2' | chpasswd &&
		pamcheck_code root 'RootTest-9f3k2' 401
}
check 'root is refused by the PAM service of WebDAV with its Linux password' \
	root_refused
check 'tasks/ldap/main.yml sets access_provider' \
	grep -qF 'option: "access_provider"' "${repo}/tasks/ldap/main.yml"
check 'tasks/ldap/main.yml sets the access filter of the test' \
	grep -qF '(!(uid=dyndns))' "${repo}/tasks/ldap/main.yml"
check 'tasks/ldap/main.yml imports the task file of the account' \
	grep -qF 'ldap/dyndns_account.yml' "${repo}/tasks/ldap/main.yml"

step 'Check that a second run of the setup changes nothing'
run_play 2
check 'The second run reports no change' recap_unchanged 2

if [ "${failures}" -ne 0 ]; then
	step 'Diagnostics'
	tail -n 40 /var/log/httpd/dyndns_error.log || true
	tail -n 20 /var/log/httpd/dyndns_access.log || true
	journalctl -u httpd -u php-fpm -u sssd --no-pager -n 60 || true
	tail -n 40 /var/log/sssd/sssd_LDAP.log 2>/dev/null || true
fi
echo
echo "Failed checks: ${failures}"
[ "${failures}" -eq 0 ]
