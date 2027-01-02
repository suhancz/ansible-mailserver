#!/bin/bash
# Test cases for the LDAP attributes of the sudo rules, the SSH keys and the
# user entries, against the directory server that tests/sssd_integration.sh
# created. tests-sssd.yml runs this script in the same container after that
# script. It adds its own users (carol and dave), so that the passwords that
# the other script changed do not matter. All passwords here are test data.
set -u
export PATH="${PATH}:/usr/local/bin"
base='dc=example,dc=test'
DM_PASSWORD='Dm-test-password-1'
carol_password='Carol-test-password-1'
dave_password='Dave-test-password-1'
carol_dn="uid=carol,ou=people,${base}"
dave_dn="uid=dave,ou=people,${base}"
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
ldif_file() { cat >"/tmp/$1.ldif"; }
dm_add() {
	ldapadd -x -H ldap://127.0.0.1 -D 'cn=Directory Manager' \
		-w "${DM_PASSWORD}" "$@"
}
dm_modify() {
	ldapmodify -x -H ldap://127.0.0.1 -D 'cn=Directory Manager' \
		-w "${DM_PASSWORD}" "$@"
}
dm_search() {
	ldapsearch -x -LLL -o ldif-wrap=no -H ldap://127.0.0.1 \
		-D 'cn=Directory Manager' -w "${DM_PASSWORD}" "$@"
}
carol_modify() {
	LDAPTLS_REQCERT=never ldapmodify -x -H ldap://127.0.0.1 -ZZ \
		-D "${carol_dn}" -w "${carol_password}" "$@"
}
# dn, operation (add, replace, delete), attribute and, if any, the value
modify_ldif() {
	printf 'dn: %s\nchangetype: modify\n%s: %s\n' "$1" "$2" "$3"
	if [ -n "${4:-}" ]; then
		printf '%s: %s\n' "$3" "$4"
	fi
}
# name, uid number, password and, if any, one more object class
user_ldif() {
	echo "dn: uid=$1,ou=people,${base}"
	printf 'objectClass: %s\n' top person organizationalPerson inetOrgPerson \
		posixAccount ${4:+"$4"}
	printf '%s\n' "uid: $1" "cn: $1" "sn: $1" "uidNumber: $2" \
		"gidNumber: $2" "homeDirectory: /home/$1" 'loginShell: /bin/bash' \
		"userPassword: $3"
}
schema_has() {
	dm_search -b cn=schema -s base attributeTypes objectClasses |
		grep -Eq -- "$1"
}
sudo_lists() { sudo -l -U carol 2>&1 | grep -q -- "$1"; }
sudo_lists_not() { ! sudo -l -U carol 2>&1 | grep -q -- "$1"; }
# What the sudo checks need, printed when the first one fails: the answer of
# sudo, the user in SSSD, the sudo lines of nsswitch.conf and sssd.conf, the
# rules in LDAP, and the logs of the sudo responder and of the domain
sudo_diagnostics() {
	echo '    sudo diagnostics:'
	echo '    --- sudo -l -U carol'
	sudo -l -U carol 2>&1 | sed 's/^/    /' || true
	echo '    --- id carol'
	id carol 2>&1 | sed 's/^/    /' || true
	echo '    --- nsswitch.conf and sssd.conf (sudo lines)'
	grep -E '^(passwd|sudoers):' /etc/nsswitch.conf | sed 's/^/    /' || true
	grep -Ei '^(services|sudo_provider|ldap_sudo|ldap_uri|entry_cache)' \
		/etc/sssd/sssd.conf | sed 's/^/    /' || true
	echo '    --- sudo rules in LDAP'
	dm_search -b "ou=SUDOers,${base}" '(objectClass=sudoRole)' \
		cn sudoUser sudoHost sudoCommand sudoOption 2>&1 | sed 's/^/    /' || true
	echo '    --- sudo library, sudo and SSSD versions'
	find /usr/lib64 -maxdepth 1 -name 'libsss_sudo.so*' 2>&1 |
		sed 's/^/    /' || true
	sudo -V 2>&1 | head -n 3 | sed 's/^/    /' || true
	rpm -q sssd libsss_sudo 2>&1 | sed 's/^/    /' || true
	echo '    --- sssd_sudo.log (last 40 lines)'
	tail -n 40 /var/log/sssd/sssd_sudo.log 2>&1 | sed 's/^/    /' || true
	echo '    --- lines about sudo in the log of the domain (last 40)'
	grep -hi sudo /var/log/sssd/sssd_*.log 2>/dev/null | tail -n 40 |
		sed 's/^/    /' || true
	echo '    --- the admin, whose rule works'
	sudo -l -U admin 2>&1 | sed 's/^/    /' || true
	echo '    --- all attributes of the rules of admin and carol'
	dm_search -b "ou=SUDOers,${base}" '(|(cn=admin)(cn=carol))' '*' '+' 2>&1 |
		sed 's/^/    /' || true
	echo '    --- carol again with the debug level 9 of SSSD'
	{ sssctl debug-level 9 || sss_debuglevel 9; } 2>&1 | sed 's/^/    /' || true
	sleep 2
	sss_cache -R
	sudo -l -U carol 2>&1 | sed 's/^/    /' || true
	echo '    --- sssd_sudo.log (last 60 lines)'
	tail -n 60 /var/log/sssd/sssd_sudo.log 2>&1 | sed 's/^/    /' || true
	echo '    --- lines about sudo in the log of the domain (last 60)'
	grep -hi sudo /var/log/sssd/sssd_*.log 2>/dev/null | tail -n 60 |
		sed 's/^/    /' || true
	echo '    --- a copy of the rule of carol with sudoRunAsUser and'
	echo '    --- sudoRunAsGroup ALL, like the rule of the admin'
	printf '%s\n' "dn: cn=carol-diag,ou=SUDOers,${base}" \
		'objectClass: top' 'objectClass: sudoRole' 'cn: carol-diag' \
		'sudoUser: carol' 'sudoHost: ALL' 'sudoCommand: /usr/bin/diag-runas' \
		'sudoRunAsUser: ALL' 'sudoRunAsGroup: ALL' >/tmp/sudo_carol_diag.ldif
	dm_add -f /tmp/sudo_carol_diag.ldif 2>&1 | sed 's/^/    /' || true
	sss_cache -R
	sleep 2
	sudo -l -U carol 2>&1 | sed 's/^/    /' || true
	ldapdelete -x -H ldap://127.0.0.1 -D 'cn=Directory Manager' \
		-w "${DM_PASSWORD}" "cn=carol-diag,ou=SUDOers,${base}" || true
	sss_cache -R
}
key_count() {
	[ "$(sss_ssh_authorizedkeys carol 2>/dev/null | grep -c '^ssh-ed25519')" \
		-eq "$1" ]
}
key_listed() {
	sss_ssh_authorizedkeys carol 2>/dev/null |
		grep -q "$(awk '{print $2}' "$1")"
}
key_not_listed() { ! key_listed "$1"; }

step 'Add the users'
must ssh-keygen -q -t ed25519 -N '' -f /tmp/attr_key1
must ssh-keygen -q -t ed25519 -N '' -f /tmp/attr_key2
must ssh-keygen -q -t ed25519 -N '' -f /tmp/attr_key3
key1="$(cat /tmp/attr_key1.pub)"
key2="$(cat /tmp/attr_key2.pub)"
key3="$(cat /tmp/attr_key3.pub)"
user_ldif carol 1004 "${carol_password}" ldapPublicKey >/tmp/carol.ldif
user_ldif dave 1005 "${dave_password}" >/tmp/dave.ldif
must dm_add -f /tmp/carol.ldif
must dm_add -f /tmp/dave.ldif
check 'SSSD resolves the user carol' wait_for 30 getent passwd carol

step 'Check the schema'
check 'The schema defines sshPublicKey with the OID of OpenSSH LPK' \
	schema_has "1[.]3[.]6[.]1[.]4[.]1[.]24552[.]500[.]1[.]1[.]1[.]13.*sshPublicKey"
check 'The schema defines the object class ldapPublicKey' \
	schema_has "'ldapPublicKey'"
check 'The schema defines the object class sudoRole' \
	schema_has "'sudoRole'"
check 'The schema defines sudoRunAsGroup' schema_has "'sudoRunAsGroup'"

step 'Check the attributes of the sudo rules'
ldif_file sudo_carol <<EOF
dn: cn=carol,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: carol
sudoUser: carol
sudoUser: %carol-group
sudoHost: ALL
sudoCommand: /usr/bin/id
sudoCommand: /usr/bin/whoami
sudoOption: !authenticate
sudoRunAsUser: root
EOF
ldif_file sudo_capital <<EOF
dn: cn=Carol-capital,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: Carol-capital
sudoUser: Carol
sudoHost: ALL
sudoCommand: /usr/bin/false
EOF
ldif_file sudo_other_host <<EOF
dn: cn=carol-other-host,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: carol-other-host
sudoUser: carol
sudoHost: other-host.example.test
sudoCommand: /usr/bin/uptime
EOF
ldif_file sudo_no_cn <<EOF
dn: sudoUser=nobody-cn,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
sudoUser: nobody-cn
sudoCommand: ALL
EOF
ldif_file sudo_unknown <<EOF
dn: cn=unknown,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: unknown
sudoUser: unknown
noSuchAttribute: value
EOF
# "/usr/bin/" followed by u with a diaeresis, as UTF-8: not an IA5 string
ldif_file sudo_non_ascii <<EOF
dn: cn=non-ascii,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: non-ascii
sudoUser: non-ascii
sudoCommand:: L3Vzci9iaW4vw7w=
EOF
check 'A sudo rule with several values per attribute is accepted' \
	dm_add -f /tmp/sudo_carol.ldif
check 'A sudo rule for Carol (capital letter) is accepted' \
	dm_add -f /tmp/sudo_capital.ldif
check 'A sudo rule for another host is accepted' \
	dm_add -f /tmp/sudo_other_host.ldif
check 'A sudo rule without cn is refused' must_fail dm_add -f /tmp/sudo_no_cn.ldif
check 'A sudo rule with an unknown attribute is refused' \
	must_fail dm_add -f /tmp/sudo_unknown.ldif
check 'A sudo command with a character outside IA5 is refused' \
	must_fail dm_add -f /tmp/sudo_non_ascii.ldif
check 'The search for sudoUser is exact: carol finds the rule' \
	bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b 'ou=SUDOers,${base}' '(sudoUser=carol)' cn | grep -q '^cn: carol\$'"
check 'The search for sudoUser is exact: CAROL finds nothing' \
	must_fail bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b 'ou=SUDOers,${base}' '(sudoUser=CAROL)' cn | grep -q '^cn:'"
# SSSD downloads the rules at its start and then at its smart refresh (every 15
# minutes by default); sss_cache -R only marks the rules that it already has as
# expired. The rules above are new, so SSSD is restarted to fetch them.
must systemctl restart sssd
must sss_cache -R
check 'sudo lists the first command of the rule of carol' \
	wait_for 15 sudo_lists '/usr/bin/id'
sudo_lists '/usr/bin/id' || sudo_diagnostics
check 'sudo lists the second command of the rule of carol' \
	sudo_lists '/usr/bin/whoami'
check 'The option !authenticate becomes NOPASSWD' sudo_lists 'NOPASSWD'
check 'The rule for Carol (capital letter) does not apply to carol' \
	sudo_lists_not '/usr/bin/false'
check 'The rule for another host does not apply here' \
	sudo_lists_not '/usr/bin/uptime'

step 'Check the attributes of the SSH keys'
modify_ldif "${carol_dn}" add sshPublicKey "${key1}" >/tmp/carol_key1.ldif
modify_ldif "${carol_dn}" add sshPublicKey "${key2}" >/tmp/carol_key2.ldif
modify_ldif "${carol_dn}" delete sshPublicKey "${key1}" \
	>/tmp/carol_key1_delete.ldif
modify_ldif "${dave_dn}" add sshPublicKey "${key3}" >/tmp/dave_key3.ldif
modify_ldif "${dave_dn}" add objectClass ldapPublicKey \
	>/tmp/dave_class.ldif
check 'The admin adds the first key to carol' dm_modify -f /tmp/carol_key1.ldif
check 'The admin adds a second key to carol' dm_modify -f /tmp/carol_key2.ldif
check 'A key cannot be added twice' must_fail dm_modify -f /tmp/carol_key1.ldif
check 'The exact search for a key finds carol' \
	bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b 'ou=people,${base}' '(sshPublicKey=${key1})' uid | \
		grep -q '^uid: carol\$'"
must sss_cache -E
check 'sss_ssh_authorizedkeys returns both keys of carol' \
	wait_for 15 key_count 2
check 'The first key is listed' key_listed /tmp/attr_key1.pub
check 'The second key is listed' key_listed /tmp/attr_key2.pub
check 'The admin deletes the first key of carol' \
	dm_modify -f /tmp/carol_key1_delete.ldif
must sss_cache -E
check 'Only one key is left after the deletion' wait_for 15 key_count 1
check 'The deleted key is not listed any more' \
	key_not_listed /tmp/attr_key1.pub
check 'The second key is still listed' key_listed /tmp/attr_key2.pub
check 'A user without the object class ldapPublicKey cannot hold a key' \
	must_fail dm_modify -f /tmp/dave_key3.ldif
check 'The admin adds the object class ldapPublicKey to dave' \
	dm_modify -f /tmp/dave_class.ldif
check 'Dave can hold a key with the object class' \
	dm_modify -f /tmp/dave_key3.ldif

step 'Check what a user may write'
modify_ldif "${carol_dn}" add sshPublicKey "${key1}" >/tmp/self_key.ldif
modify_ldif "${carol_dn}" replace mail carol-new@example.test \
	>/tmp/self_mail.ldif
modify_ldif "${carol_dn}" add objectClass posixGroup >/tmp/self_class.ldif
modify_ldif "${carol_dn}" add description 'set by carol' \
	>/tmp/self_description.ldif
modify_ldif "cn=admin,ou=SUDOers,${base}" replace sudoCommand /usr/bin/true \
	>/tmp/self_sudo_change.ldif
modify_ldif "cn=carol,ou=SUDOers,${base}" add sudoCommand ALL \
	>/tmp/self_sudo_own.ldif
ldif_file self_sudo_new <<EOF
dn: cn=carol-self,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: carol-self
sudoUser: carol
sudoHost: ALL
sudoCommand: ALL
EOF
modify_ldif "${carol_dn}" delete homeDirectory >/tmp/delete_home.ldif
modify_ldif "${carol_dn}" replace uidNumber abc >/tmp/uid_text.ldif
check 'Carol writes a key to her own entry over StartTLS' \
	carol_modify -f /tmp/self_key.ldif
check 'Carol cannot write her mail address' \
	must_fail carol_modify -f /tmp/self_mail.ldif
check 'Carol cannot add an object class to her entry' \
	must_fail carol_modify -f /tmp/self_class.ldif
check 'Carol cannot add a description to her entry' \
	must_fail carol_modify -f /tmp/self_description.ldif
check 'Carol cannot change the sudo rule of the admin' \
	must_fail carol_modify -f /tmp/self_sudo_change.ldif
check 'Carol cannot change her own sudo rule' \
	must_fail carol_modify -f /tmp/self_sudo_own.ldif
check 'Carol cannot add a sudo rule for herself' \
	must_fail carol_modify -f /tmp/self_sudo_new.ldif
check 'The sudo rule of the admin did not change' \
	bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b 'cn=admin,ou=SUDOers,${base}' sudoCommand | \
		grep -qx 'sudoCommand: ALL'"
check 'No sudo rule for carol-self exists' \
	must_fail dm_search -b "cn=carol-self,ou=SUDOers,${base}" -s base dn

step 'Check the attributes of the user entries'
check 'A text as uidNumber is refused' must_fail dm_modify -f /tmp/uid_text.ldif
check 'The posixAccount needs its homeDirectory' \
	must_fail dm_modify -f /tmp/delete_home.ldif
check 'The uidNumber of carol is still the number' \
	bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b '${carol_dn}' -s base uidNumber | \
		grep -qx 'uidNumber: 1004'"

if [ "${failures}" -ne 0 ]; then
	step 'Diagnostics'
	dm_search -b "ou=SUDOers,${base}" || true
	dm_search -b "${carol_dn}" -s base || true
	journalctl -u sssd -u 'dirsrv@test' --no-pager -n 60 || true
fi
echo
echo "Failed checks (attributes): ${failures}"
[ "${failures}" -eq 0 ]
