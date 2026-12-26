#!/bin/bash
# Integration test of SSSD against a real 389 Directory Server, started by
# .github/workflows/tests-sssd.yml in an AlmaLinux 8 container with systemd.
# It creates an instance, runs the real task files tasks/ldap/schema.yml and
# tasks/ldap/sudo_ssh.yml (through tests/sssd_integration.yml), adds three
# users and checks what SSSD, sudo and sshd make of them, how the users and the
# admin change passwords (directly in LDAP and through SSSD and PAM), that
# nobody changes a password without authenticating and how the admin resets
# the passwords of others. The sssd.conf of the test repeats the sudo and ssh
# options of tasks/ldap/main.yml (that task also needs Kolab); the last checks
# compare the option names. All passwords here are test data.
#
# The connections of SSSD use ldaps:// as in the role. The helpers below that
# use ldap://127.0.0.1 are on purpose (tests/test_ldaps_only.py lists the
# reasons): the instance is filled over the loopback address, and the checks of
# the ACIs need a connection without TLS (which must be refused), with
# StartTLS (-ZZ) and without a bind.
set -u
export ANSIBLE_ROLES_PATH=/roles
export ANSIBLE_NOCOLOR=1
export PATH="${PATH}:/usr/local/bin"
repo=/roles/ansible_mailserver
domain=example.test
base='dc=example,dc=test'
export DM_PASSWORD='Dm-test-password-1'
# The directory server checks the new passwords of the users (at least 8
# characters, three kinds of characters, no part of the name of the user), so
# no password holds the name of its user
admin_password='Ops-lab-secret-1'
admin_new_password='Ops-lab-secret-2'
alice_password='Ann-lab-secret-1'
alice_new_password='Ann-lab-secret-2'
alice_pam_password='Ann-pam-Pw-3-9xZ!'
alice_reset_password='Ann-reset-Pw-4-7qW!'
alice_modify_password='Ann-reset-Pw-5-3kL!'
bob_password='Ben-lab-secret-1'
bob_reset_password='Ben-lab-secret-2'
bob_second_reset_password='Ben-lab-secret-3'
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
# The directory server of the test has a self-signed certificate, so the LDAP
# modules of the role (ldaps://) must not verify it, like the helpers below.
run_play() {
	LDAPTLS_REQCERT=never ansible-playbook -v -i localhost, -c local \
		-e ansible_python_interpreter=/usr/bin/python3.12 \
		-e "role_tasks_file=$1" "${repo}/tests/sssd_integration.yml" \
		>"/tmp/play-$2.log" 2>&1
	local rc=$?
	tail -n 40 "/tmp/play-$2.log"
	return "${rc}"
}
# A second run must change nothing; when it does, name the tasks that did
recap_unchanged() {
	local log="/tmp/play-$1.log"
	if grep -Eq 'changed=0 +unreachable=0 +failed=0' "${log}"; then
		return 0
	fi
	echo "Tasks of run $1 that reported a change:"
	awk '/^TASK \[/ { task = $0 } /^changed: / { print task; print "    " $0 }' "${log}"
	echo "Recap of run $1:"
	grep -E 'ok=[0-9]+ +changed=' "${log}"
	return 1
}
dm() {
	ldapadd -x -H ldap://127.0.0.1 -D 'cn=Directory Manager' \
		-w "${DM_PASSWORD}"
}
ldap_as() {
	local user="$1" password="$2"
	shift 2
	LDAPTLS_REQCERT=never ldapmodify -x -H ldap://127.0.0.1 \
		-D "uid=${user},ou=people,${base}" -w "${password}" "$@"
}
# ldappasswd as a user: the user, the password, the user whose password
# changes, the new password and the options for the connection (-ZZ); the
# server is 127.0.0.1 unless LDAP_HOST is set
passwd_as() {
	local user="$1" password="$2" target="$3" new="$4"
	shift 4
	LDAPTLS_REQCERT=never ldappasswd -x -H "ldap://${LDAP_HOST:-127.0.0.1}" \
		"$@" -D "uid=${user},ou=people,${base}" -w "${password}" \
		-s "${new}" "uid=${target},ou=people,${base}"
}
# The same through the other address of the host, which is not 127.0.0.1
remote_passwd_as() { LDAP_HOST="${host_address}" passwd_as "$@"; }
# ldappasswd without a bind: the user whose password changes, the new
# password and the options for the connection (-ZZ)
anonymous_passwd() {
	local target="$1" new="$2"
	shift 2
	LDAPTLS_REQCERT=never ldappasswd -x -H ldap://127.0.0.1 "$@" \
		-s "${new}" "uid=${target},ou=people,${base}"
}
# A bind with a DN and an empty password is an unauthenticated bind: the
# server must refuse it, and it must not give the access of the user
empty_password_passwd() {
	LDAPTLS_REQCERT=never ldappasswd -x -H ldap://127.0.0.1 -ZZ \
		-D "uid=$1,ou=people,${base}" -w '' \
		-s "$2" "uid=$1,ou=people,${base}"
}
anonymous_modify() {
	LDAPTLS_REQCERT=never ldapmodify -x -H ldap://127.0.0.1 -ZZ -f "$1"
}
bind_as() {
	LDAPTLS_REQCERT=never ldapwhoami -x -H ldap://127.0.0.1 -ZZ \
		-D "uid=$1,ou=people,${base}" -w "$2"
}
# su (login) or passwd (with a new password) through PAM: the user, the
# current password and, to change it, the new password
pam_passwd() { python3.12 "${repo}/tests/sssd_passwd.py" "$@"; }
# ldapsearch prints userPassword as base64 (userPassword:: ...), so the value
# is decoded before it is compared
stored_hashed() {
	local line stored
	line="$(ldapsearch -x -LLL -o ldif-wrap=no -H ldap://127.0.0.1 \
		-D 'cn=Directory Manager' -w "${DM_PASSWORD}" -b "${base}" \
		"(uid=$1)" userPassword | grep -i '^userPassword' | head -n 1)"
	if [[ "${line}" == userPassword::\ * ]]; then
		stored="$(printf '%s' "${line#userPassword:: }" | base64 -d | tr -d '\0')"
	else
		stored="${line}"
	fi
	[[ "${stored}" == *'{'*'}'* ]] && [[ "${stored}" != *"$2"* ]]
}
user_ldif() {
	cat <<EOF
dn: uid=$1,ou=people,${base}
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: ldapPublicKey
uid: $1
cn: $1
sn: $1
uidNumber: $2
gidNumber: $2
homeDirectory: /home/$1
loginShell: /bin/bash
userPassword: $3

EOF
}
modify_ldif() {
	cat <<EOF
dn: uid=$1,ou=people,${base}
changetype: modify
replace: $2
$2: $3
EOF
}
sudo_admin() { sudo -l -U admin 2>&1 | grep -Eq '[(]ALL : ALL[)] ALL'; }
sudo_alice() { sudo -l -U alice 2>&1 | grep -q 'not allowed to run sudo'; }
key_visible() {
	sss_ssh_authorizedkeys alice 2>/dev/null |
		grep -q "$(awk '{print $2}' /tmp/alice_key.pub)"
}
ssh_as() {
	ssh -i /tmp/alice_key -o StrictHostKeyChecking=no \
		-o UserKnownHostsFile=/dev/null -o BatchMode=yes \
		-o IdentitiesOnly=yes "$1@127.0.0.1" true
}

step 'Install the packages'
must dnf -y -q module enable 389-ds
must dnf -y -q install 389-ds-base openldap-clients sssd sssd-ldap sssd-tools \
	sudo openssh-server openssh-clients authselect git passwd util-linux hostname \
	python3.12 python3.12-pip
must python3.12 -m pip install --quiet --upgrade pip ansible-core pexpect
# Galaxy answers 503 now and then: three attempts, then the git fallback
must bash "${repo}/tests/galaxy_install.sh" "${repo}/collections/requirements.yml"

step 'Create the directory server instance'
echo "127.0.0.1 ${domain}" >>/etc/hosts
cat >/tmp/instance.inf <<EOF
[general]
config_version = 2

[slapd]
instance_name = test
root_password = ${DM_PASSWORD}
self_sign_cert = True

[backend-userroot]
suffix = ${base}
create_suffix_entry = True
sample_entries = no
EOF
must dscreate from-file /tmp/instance.inf
must wait_for 30 ldapsearch -x -H ldap://127.0.0.1 \
	-D 'cn=Directory Manager' -w "${DM_PASSWORD}" -b "${base}" -s base

step 'Run tasks/ldap/schema.yml of the role'
must run_play ldap/schema.yml schema-1
must wait_for 30 ldapsearch -x -H ldap://127.0.0.1 \
	-D 'cn=Directory Manager' -w "${DM_PASSWORD}" -b "${base}" -s base

step 'Add the users'
must ssh-keygen -A
must systemctl enable --now sshd
dm <<EOF
dn: ou=people,${base}
objectClass: top
objectClass: organizationalUnit
ou: people

EOF
user_ldif admin 1001 "${admin_password}" | must dm
user_ldif alice 1002 "${alice_password}" | must dm
user_ldif bob 1003 "${bob_password}" | must dm
for entry in admin:1001 alice:1002 bob:1003; do
	mkdir -p "/home/${entry%%:*}"
	chown "${entry##*:}:${entry##*:}" "/home/${entry%%:*}"
done

step 'Run tasks/ldap/sudo_ssh.yml of the role'
must run_play ldap/sudo_ssh.yml rules-1

# SSSD talks to the directory server over LDAPS, as the role does: the ldaps://
# URI, ldap_id_use_start_tls and the certificate check are the options of
# tasks/ldap/main.yml (the self-signed certificate of the test is not
# checked). The ACI for the passwords needs a TLS connection, so SSSD cannot
# change a password without it
step 'Configure SSSD with the options of the role'
cat >/etc/sssd/sssd.conf <<EOF
[sssd]
services = nss, pam, sudo, ssh
domains = LDAP

[domain/LDAP]
id_provider = ldap
auth_provider = ldap
chpass_provider = ldap
sudo_provider = ldap
ldap_uri = ldaps://${domain}
ldap_chpass_uri = ldaps://${domain}
ldap_search_base = ${base}
ldap_sudo_search_base = ou=SUDOers,${base}
ldap_user_ssh_public_key = sshPublicKey
ldap_schema = rfc2307bis
ldap_group_member = uniqueMember
ldap_default_bind_dn = cn=Directory Manager
ldap_default_authtok_type = password
ldap_default_authtok = ${DM_PASSWORD}
ldap_id_use_start_tls = True
ldap_tls_reqcert = never
enumerate = True
entry_cache_timeout = 5
EOF
chmod 600 /etc/sssd/sssd.conf
must authselect select sssd with-sudo --force
must systemctl enable --now sssd

step 'Check the sudo rules'
check 'SSSD resolves the user alice' wait_for 30 getent passwd alice
check 'The admin may run every command as every user and group' \
	wait_for 15 sudo_admin
check 'A user without a rule is not allowed to run sudo' sudo_alice

step 'Check the ACIs'
must ssh-keygen -q -t ed25519 -N '' -f /tmp/alice_key
must ssh-keygen -q -t ed25519 -N '' -f /tmp/bob_key
modify_ldif alice sshPublicKey "$(cat /tmp/alice_key.pub)" >/tmp/alice_key.ldif
modify_ldif bob sshPublicKey "$(cat /tmp/alice_key.pub)" >/tmp/bob_key.ldif
modify_ldif alice uidNumber 4242 >/tmp/alice_uid.ldif
modify_ldif bob description 'set by the admin' >/tmp/bob_description.ldif
check 'Alice cannot write her key without TLS' \
	must_fail ldap_as alice "${alice_password}" -f /tmp/alice_key.ldif
check 'Alice cannot write the key of bob' \
	must_fail ldap_as alice "${alice_password}" -ZZ -f /tmp/bob_key.ldif
check 'Alice cannot write another attribute of her entry' \
	must_fail ldap_as alice "${alice_password}" -ZZ -f /tmp/alice_uid.ldif
check 'Alice writes her own key over StartTLS' \
	ldap_as alice "${alice_password}" -ZZ -f /tmp/alice_key.ldif
check 'The admin writes an entry of another user from the host' \
	ldap_as admin "${admin_password}" -f /tmp/bob_description.ldif

step 'Check the SSH keys'
check 'sss_ssh_authorizedkeys returns the key of alice' wait_for 15 key_visible
check 'Alice logs in over ssh with the key from LDAP' wait_for 10 ssh_as alice
check 'Bob cannot log in with the key of alice' must_fail ssh_as bob

# The role adds the ACI for the passwords of the users
# (templates/ldap/user_password_access.ldif.j2). A failure of the first check
# says that the users cannot change their own password.
step 'Check the password updates'
check 'The passwords are stored as hashes, not in clear text' \
	stored_hashed alice "${alice_password}"
check 'Alice binds with her password' bind_as alice "${alice_password}"
check 'Alice changes her own password over StartTLS' \
	passwd_as alice "${alice_password}" alice "${alice_new_password}" -ZZ
check 'Alice binds with the new password' \
	bind_as alice "${alice_new_password}"
check 'Alice cannot bind with the old password' \
	must_fail bind_as alice "${alice_password}"
check 'The new password is stored as a hash' \
	stored_hashed alice "${alice_new_password}"
check 'Alice cannot change the password of bob' \
	must_fail passwd_as alice "${alice_new_password}" bob 'Not-allowed-1' -ZZ
check 'Bob still binds with his password' bind_as bob "${bob_password}"
check 'The admin resets the password of bob' \
	passwd_as admin "${admin_password}" bob "${bob_reset_password}" -ZZ
check 'Bob binds with the password set by the admin' \
	bind_as bob "${bob_reset_password}"
check 'Bob cannot bind with his old password' \
	must_fail bind_as bob "${bob_password}"
check 'The key of alice still works after her password change' \
	wait_for 10 ssh_as alice

step 'Check the password changes without authentication'
modify_ldif alice userPassword 'Anonymous-3' >/tmp/anonymous_password.ldif
check 'An anonymous password change over StartTLS fails' \
	must_fail anonymous_passwd alice 'Anonymous-1' -ZZ
check 'An anonymous password change without TLS fails' \
	must_fail anonymous_passwd alice 'Anonymous-2'
check 'An anonymous password change of the admin fails' \
	must_fail anonymous_passwd admin 'Anonymous-4' -ZZ
check 'An anonymous modification of userPassword fails' \
	must_fail anonymous_modify /tmp/anonymous_password.ldif
check 'A bind with an empty password does not change a password' \
	must_fail empty_password_passwd alice 'Anonymous-5'
check 'A wrong password does not change a password' \
	must_fail passwd_as alice 'Wrong-password-1' alice 'Anonymous-6' -ZZ
check 'The right password without TLS does not change a password' \
	must_fail passwd_as alice "${alice_new_password}" alice 'Anonymous-7'
check 'Alice still binds with her own password' \
	bind_as alice "${alice_new_password}"
check 'Bob still binds with the password set by the admin' \
	bind_as bob "${bob_reset_password}"
check 'The admin still binds with the password of the admin' \
	bind_as admin "${admin_password}"
for attempt in Anonymous-1 Anonymous-2 Anonymous-3 Anonymous-4 Anonymous-5 \
	Anonymous-6 Anonymous-7; do
	check "No user binds with the password ${attempt}" \
		must_fail bind_as alice "${attempt}"
done

# su and passwd run as the user nobody (tests/sssd_passwd.py), so that PAM
# asks for the password and pam_sss checks it with the directory server;
# passwd changes the password through SSSD (chpass_provider = ldap)
step 'Check the password changes through SSSD and PAM'
must sss_cache -E
check 'su accepts the password of alice through pam_sss' \
	wait_for 10 pam_passwd alice "${alice_new_password}"
check 'su refuses a wrong password' \
	must_fail pam_passwd alice 'Wrong-password-1'
check 'passwd refuses a wrong current password' \
	must_fail pam_passwd alice 'Wrong-password-1' "${alice_pam_password}"
check 'The password did not change after the wrong current password' \
	bind_as alice "${alice_new_password}"
check 'passwd refuses a weak new password' \
	must_fail pam_passwd alice "${alice_new_password}" 123
check 'The password did not change after the weak password' \
	bind_as alice "${alice_new_password}"
check 'Alice changes her password with passwd through SSSD' \
	pam_passwd alice "${alice_new_password}" "${alice_pam_password}"
check 'The directory server accepts the new password' \
	bind_as alice "${alice_pam_password}"
check 'The directory server refuses the old password' \
	must_fail bind_as alice "${alice_new_password}"
check 'The new password is stored as a hash' \
	stored_hashed alice "${alice_pam_password}"
check 'su accepts the new password' pam_passwd alice "${alice_pam_password}"
check 'su refuses the old password' \
	must_fail pam_passwd alice "${alice_new_password}"
check 'The new password of alice does not log in as bob' \
	must_fail pam_passwd bob "${alice_pam_password}"
check 'Bob logs in with the password the admin set' \
	pam_passwd bob "${bob_reset_password}"
check 'The key of alice still works after the change through PAM' \
	wait_for 10 ssh_as alice

# The admin has full access over TLS and from 127.0.0.1 only
# (templates/ldap/admin_full_access.ldif.j2): a reset over the other address
# of the host without TLS must fail
step 'Check the administrative password resets'
host_address="$(hostname -I | awk '{print $1}')"
check 'The admin resets the password of alice over StartTLS' \
	passwd_as admin "${admin_password}" alice "${alice_reset_password}" -ZZ
check 'Alice binds with the password set by the admin' \
	bind_as alice "${alice_reset_password}"
check 'Alice cannot bind with the password she set herself' \
	must_fail bind_as alice "${alice_pam_password}"
check 'The reset password is stored as a hash' \
	stored_hashed alice "${alice_reset_password}"
check 'su accepts the reset password through pam_sss' \
	wait_for 10 pam_passwd alice "${alice_reset_password}"
check 'su refuses the password before the reset' \
	must_fail pam_passwd alice "${alice_pam_password}"
check 'Alice changes the reset password herself with passwd' \
	pam_passwd alice "${alice_reset_password}" "${alice_pam_password}"
check 'The admin resets the password of bob from the host' \
	passwd_as admin "${admin_password}" bob "${bob_second_reset_password}" -ZZ
check 'Bob binds with the second reset password' \
	bind_as bob "${bob_second_reset_password}"
check 'The admin sets a password with ldapmodify over StartTLS' \
	bash -c "$(declare -f modify_ldif ldap_as); base='${base}'; \
		modify_ldif alice userPassword '${alice_modify_password}' >/tmp/alice_modify.ldif; \
		ldap_as admin '${admin_password}' -ZZ -f /tmp/alice_modify.ldif"
check 'Alice binds with the password set by ldapmodify' \
	bind_as alice "${alice_modify_password}"
if [ -n "${host_address}" ]; then
	check 'The admin cannot reset a password over the other address without TLS' \
		must_fail remote_passwd_as admin "${admin_password}" alice 'Remote-pw-1'
	check 'The admin resets a password over the other address with StartTLS' \
		remote_passwd_as admin "${admin_password}" alice "${alice_reset_password}" -ZZ
	check 'Alice binds with the password set over the other address' \
		bind_as alice "${alice_reset_password}"
fi
check 'Alice cannot reset the password of the admin' \
	must_fail passwd_as alice "${alice_reset_password}" admin 'Not-allowed-2' -ZZ
check 'The admin still binds with the old password' \
	bind_as admin "${admin_password}"
check 'The admin changes the own password' \
	passwd_as admin "${admin_password}" admin "${admin_new_password}" -ZZ
check 'The admin binds with the new password' \
	bind_as admin "${admin_new_password}"
check 'The admin cannot bind with the old password' \
	must_fail bind_as admin "${admin_password}"
check 'The admin may still run sudo after the password change' sudo_admin
check 'The key of alice still works after the resets' wait_for 10 ssh_as alice

step 'Check that a second run changes nothing'
run_play ldap/schema.yml schema-2
check 'The second run of schema.yml reports no change' recap_unchanged schema-2
run_play ldap/sudo_ssh.yml rules-2
check 'The second run of sudo_ssh.yml reports no change' recap_unchanged rules-2

step 'Check that the test repeats the options of the role'
for option in ldap_sudo_search_base ldap_user_ssh_public_key ldap_chpass_uri \
	'nss, pam, autofs, sudo, ssh' 'ou=SUDOers,dc='; do
	check "tasks/ldap/main.yml sets ${option}" \
		grep -qF "${option}" "${repo}/tasks/ldap/main.yml"
done

if [ "${failures}" -ne 0 ]; then
	step 'Diagnostics'
	journalctl -u sssd -u 'dirsrv@test' -u sshd --no-pager -n 80 || true
	tail -n 40 /var/log/sssd/*.log 2>/dev/null || true
	ldapsearch -x -H ldap://127.0.0.1 -D 'cn=Directory Manager' \
		-w "${DM_PASSWORD}" -b "ou=SUDOers,${base}" || true
fi
echo
echo "Failed checks: ${failures}"
[ "${failures}" -eq 0 ]
