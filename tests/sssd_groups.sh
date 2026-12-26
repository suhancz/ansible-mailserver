#!/bin/bash
# Test cases for nested LDAP groups, against the directory server that
# tests/sssd_integration.sh created. tests-sssd.yml runs this script in the same
# container after that script and after tests/sssd_attributes.sh. It adds its
# own users (erin, frank and grace) and groups (groupOfUniqueNames with
# posixGroup, members in uniqueMember, as SSSD reads them with
# ldap_schema = rfc2307bis). All passwords here are test data.
#
# The groups, the members of which are groups:
#   staff (erin) <- engineering (staff, frank) <- all-employees (engineering)
#   <- company (all-employees)
#   loop-a (loop-b, grace) and loop-b (loop-a), which contain each other
# SSSD follows two levels of nesting unless ldap_group_nesting_level says
# otherwise; the role does not set it, so the first checks use the default.
set -u
export PATH="${PATH}:/usr/local/bin"
base='dc=example,dc=test'
DM_PASSWORD='Dm-test-password-1'
erin_dn="uid=erin,ou=people,${base}"
frank_dn="uid=frank,ou=people,${base}"
grace_dn="uid=grace,ou=people,${base}"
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
# name, uid number; the primary group is primary (2000)
user_ldif() {
	echo "dn: uid=$1,ou=people,${base}"
	printf 'objectClass: %s\n' top person organizationalPerson inetOrgPerson \
		posixAccount
	printf '%s\n' "uid: $1" "cn: $1" "sn: $1" "uidNumber: $2" \
		'gidNumber: 2000' "homeDirectory: /home/$1" 'loginShell: /bin/bash' \
		"userPassword: $1-Test-password-1"
}
# name, gid number and the DNs of the members (users or groups)
group_ldif() {
	local name="$1" gid="$2" member
	shift 2
	echo "dn: cn=${name},ou=groups,${base}"
	printf 'objectClass: %s\n' top groupOfUniqueNames posixGroup
	printf '%s\n' "cn: ${name}" "gidNumber: ${gid}"
	for member in "$@"; do
		echo "uniqueMember: ${member}"
	done
}
group_dn() { echo "cn=$1,ou=groups,${base}"; }
# dn, operation (add, replace, delete), attribute and the value
modify_ldif() {
	printf 'dn: %s\nchangetype: modify\n%s: %s\n%s: %s\n' "$1" "$2" "$3" "$3" "$4"
}
in_group() { id -nG "$1" 2>/dev/null | tr ' ' '\n' | grep -qx "$2"; }
not_in_group() { ! in_group "$@"; }
group_lists() {
	getent group "$1" | cut -d: -f4 | tr ',' '\n' | grep -qx "$2"
}
sudo_lists() { sudo -l -U "$1" 2>&1 | grep -q -- "$2"; }
sudo_lists_not() { ! sudo -l -U "$1" 2>&1 | grep -q -- "$2"; }
# Printed when the first sudo check fails: the answer of sudo for the user, the
# groups of the user, the rule in LDAP and the logs of SSSD about sudo
sudo_diagnostics() {
	echo "    sudo diagnostics for $1:"
	echo '    --- sudo -l -U'
	sudo -l -U "$1" 2>&1 | sed 's/^/    /' || true
	echo '    --- id'
	id "$1" 2>&1 | sed 's/^/    /' || true
	echo '    --- sudo lines of nsswitch.conf and sssd.conf'
	grep -E '^sudoers:' /etc/nsswitch.conf | sed 's/^/    /' || true
	grep -Ei '^(services|sudo_provider|ldap_sudo|ldap_group)' \
		/etc/sssd/sssd.conf | sed 's/^/    /' || true
	echo '    --- sudo rules in LDAP'
	dm_search -b "ou=SUDOers,${base}" '(objectClass=sudoRole)' \
		cn sudoUser sudoHost sudoCommand 2>&1 | sed 's/^/    /' || true
	echo '    --- sssd_sudo.log (last 40 lines)'
	tail -n 40 /var/log/sssd/sssd_sudo.log 2>&1 | sed 's/^/    /' || true
	echo '    --- lines about sudo in the SSSD logs (last 40)'
	grep -hi sudo /var/log/sssd/sssd_*.log 2>/dev/null | tail -n 40 |
		sed 's/^/    /' || true
	echo '    --- the admin, whose rule works'
	sudo -l -U admin 2>&1 | sed 's/^/    /' || true
	echo '    --- all attributes of the rules of admin and engineering'
	dm_search -b "ou=SUDOers,${base}" '(|(cn=admin)(cn=engineering))' '*' '+' \
		2>&1 | sed 's/^/    /' || true
	echo "    --- $1 again with the debug level 9 of SSSD"
	{ sssctl debug-level 9 || sss_debuglevel 9; } 2>&1 | sed 's/^/    /' || true
	sleep 2
	sss_cache -R
	sudo -l -U "$1" 2>&1 | sed 's/^/    /' || true
	echo '    --- sssd_sudo.log (last 60 lines)'
	tail -n 60 /var/log/sssd/sssd_sudo.log 2>&1 | sed 's/^/    /' || true
	echo '    --- lines about sudo in the SSSD logs (last 60)'
	grep -hi sudo /var/log/sssd/sssd_*.log 2>/dev/null | tail -n 60 |
		sed 's/^/    /' || true
	echo '    --- a copy of the rule of engineering with sudoRunAsUser and'
	echo '    --- sudoRunAsGroup ALL, like the rule of the admin'
	printf '%s\n' "dn: cn=engineering-diag,ou=SUDOers,${base}" \
		'objectClass: top' 'objectClass: sudoRole' 'cn: engineering-diag' \
		'sudoUser: %engineering' 'sudoHost: ALL' \
		'sudoCommand: /usr/bin/diag-runas' \
		'sudoRunAsUser: ALL' 'sudoRunAsGroup: ALL' >/tmp/sudo_engineering_diag.ldif
	dm_add -f /tmp/sudo_engineering_diag.ldif 2>&1 | sed 's/^/    /' || true
	sss_cache -R
	sleep 2
	sudo -l -U "$1" 2>&1 | sed 's/^/    /' || true
	ldapdelete -x -H ldap://127.0.0.1 -D 'cn=Directory Manager' \
		-w "${DM_PASSWORD}" "cn=engineering-diag,ou=SUDOers,${base}" || true
	sss_cache -R
}

step 'Add the users and the groups'
ldif_file groups_ou <<EOF
dn: ou=groups,${base}
objectClass: top
objectClass: organizationalUnit
ou: groups
EOF
must dm_add -f /tmp/groups_ou.ldif
user_ldif erin 1006 >/tmp/erin.ldif
user_ldif frank 1007 >/tmp/frank.ldif
user_ldif grace 1008 >/tmp/grace.ldif
for name in erin frank grace; do
	must dm_add -f "/tmp/${name}.ldif"
done
group_ldif primary 2000 "${erin_dn}" "${frank_dn}" "${grace_dn}" \
	>/tmp/group_primary.ldif
group_ldif staff 2001 "${erin_dn}" >/tmp/group_staff.ldif
group_ldif engineering 2002 "$(group_dn staff)" "${frank_dn}" \
	>/tmp/group_engineering.ldif
group_ldif all-employees 2003 "$(group_dn engineering)" \
	>/tmp/group_all_employees.ldif
group_ldif company 2004 "$(group_dn all-employees)" >/tmp/group_company.ldif
group_ldif loop-a 2005 "$(group_dn loop-b)" "${grace_dn}" \
	>/tmp/group_loop_a.ldif
group_ldif loop-b 2006 "$(group_dn loop-a)" >/tmp/group_loop_b.ldif
for name in primary staff engineering all_employees company loop_a loop_b; do
	check "The group ${name} is accepted" \
		dm_add -f "/tmp/group_${name}.ldif"
done
ldif_file sudo_engineering <<EOF
dn: cn=engineering,ou=SUDOers,${base}
objectClass: top
objectClass: sudoRole
cn: engineering
sudoUser: %engineering
sudoHost: ALL
sudoCommand: /usr/bin/hostname
EOF
must dm_add -f /tmp/sudo_engineering.ldif
# SSSD finds a rule that is added after its start only at its smart refresh (15
# minutes by default), so SSSD is restarted to download the rule
must systemctl restart sssd
must sss_cache -E
must sss_cache -R
check 'SSSD resolves the user erin' wait_for 30 getent passwd erin

step 'Check the nested groups in LDAP'
check 'The group engineering has the group staff as a member' \
	bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b 'ou=groups,${base}' \
		'(uniqueMember=$(group_dn staff))' cn | grep -qx 'cn: engineering'"
check 'The group staff has no group as a member' \
	must_fail bash -c "$(declare -f dm_search); DM_PASSWORD='${DM_PASSWORD}'; \
		dm_search -b 'ou=groups,${base}' \
		'(uniqueMember=$(group_dn primary))' cn | grep -q '^cn:'"

step 'Check the nested groups through SSSD'
check 'Erin is in the group staff (direct member)' \
	wait_for 20 in_group erin staff
check 'Erin is in the group engineering (one level)' \
	wait_for 20 in_group erin engineering
check 'Erin is in the group all-employees (two levels)' \
	wait_for 20 in_group erin all-employees
check 'Erin is not in the group company (three levels, beyond the default)' \
	not_in_group erin company
check 'Frank is in the group engineering' wait_for 20 in_group frank engineering
check 'Frank is in the group all-employees' \
	wait_for 20 in_group frank all-employees
check 'Frank is not in the group staff (a group does not go down)' \
	not_in_group frank staff
check 'Grace is not in the group engineering' not_in_group grace engineering
check 'The group engineering lists erin and frank' \
	bash -c "$(declare -f group_lists); \
		group_lists engineering erin && group_lists engineering frank"
check 'The group engineering keeps its number' \
	bash -c "[ \"\$(getent group engineering | cut -d: -f3)\" = 2002 ]"

step 'Check the sudo rule of a group with nested members'
check 'The rule for the group engineering applies to erin' \
	wait_for 15 sudo_lists erin '/usr/bin/hostname'
sudo_lists erin '/usr/bin/hostname' || sudo_diagnostics erin
check 'The rule for the group engineering applies to frank' \
	sudo_lists frank '/usr/bin/hostname'
check 'The rule for the group engineering does not apply to grace' \
	sudo_lists_not grace '/usr/bin/hostname'

step 'Check groups that contain each other'
check 'The lookup of a user in a loop of groups ends' \
	timeout 60 id grace
check 'Grace is in the group loop-a' wait_for 20 in_group grace loop-a
check 'Grace is in the group loop-b through loop-a' \
	wait_for 20 in_group grace loop-b

step 'Check a user that joins a nested group'
modify_ldif "$(group_dn staff)" add uniqueMember "${grace_dn}" \
	>/tmp/grace_joins_staff.ldif
must dm_modify -f /tmp/grace_joins_staff.ldif
must sss_cache -E
must sss_cache -R
check 'Grace is in the group staff after she joined' \
	wait_for 20 in_group grace staff
check 'Grace is in the group engineering through staff' \
	wait_for 20 in_group grace engineering
check 'The rule for the group engineering applies to grace now' \
	wait_for 15 sudo_lists grace '/usr/bin/hostname'

step 'Check a deeper nesting level'
must sed -i '/^\[domain\/LDAP\]/a ldap_group_nesting_level = 4' \
	/etc/sssd/sssd.conf
must systemctl restart sssd
must sss_cache -E
check 'SSSD resolves erin after the restart' wait_for 30 getent passwd erin
check 'Erin is in the group company with ldap_group_nesting_level = 4' \
	wait_for 20 in_group erin company

step 'Check a group that leaves a nested group'
modify_ldif "$(group_dn engineering)" delete uniqueMember "$(group_dn staff)" \
	>/tmp/staff_leaves_engineering.ldif
must dm_modify -f /tmp/staff_leaves_engineering.ldif
must sss_cache -E
must sss_cache -R
check 'Erin is not in the group engineering any more' \
	wait_for 20 not_in_group erin engineering
check 'Erin is not in the group all-employees any more' \
	wait_for 20 not_in_group erin all-employees
check 'Erin is not in the group company any more' \
	wait_for 20 not_in_group erin company
check 'Erin is still in the group staff' in_group erin staff
check 'Frank is still in the group all-employees' \
	in_group frank all-employees
check 'The group engineering does not list erin any more' \
	must_fail group_lists engineering erin
check 'The rule for the group engineering does not apply to erin any more' \
	wait_for 15 sudo_lists_not erin '/usr/bin/hostname'
check 'The rule for the group engineering still applies to frank' \
	sudo_lists frank '/usr/bin/hostname'

if [ "${failures}" -ne 0 ]; then
	step 'Diagnostics'
	dm_search -b "ou=groups,${base}" || true
	for name in erin frank grace; do
		id "${name}" || true
	done
	grep -n 'nesting' /etc/sssd/sssd.conf || true
	tail -n 40 /var/log/sssd/*.log 2>/dev/null || true
fi
echo
echo "Failed checks (groups): ${failures}"
[ "${failures}" -eq 0 ]
