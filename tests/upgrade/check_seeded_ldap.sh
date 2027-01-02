#!/usr/bin/env bash
# Checks the users of tests/upgrade/seed_ldap.sh in the directory server that
# setup-kolab made. It runs in the container after the new role was applied.
# A bind as the user with the old password proves that the password hash was
# kept, and the entry must have the Kolab object classes.
#
# When a check fails, the log says why: the exit code of the bind and of the
# search, and what Directory Manager sees (the suffixes of the server, the
# entries with uid=seed*, and the scheme of their password hash, never the hash).
#
# Usage: check_seeded_ldap.sh DOMAIN [HOST]
set -uo pipefail

domain="${1:?usage: check_seeded_ldap.sh DOMAIN [HOST]}"
host="${2:-testhost}"
base="dc=${domain//./,dc=}"
socket="ldapi://%2Frun%2Fslapd-${host}.socket"
secrets=/var/lib/mailserver-state/secrets.yml
failed=0

say() {
	echo "##### seed-check: $*"
}

# What Directory Manager sees, to tell a missing entry from a refused bind. The
# password of the manager may be unreadable or changed by setup-kolab; that is
# said too.
show_directory() {
	local dm_password password_file
	dm_password="$(sed -n 's/^ldap_admin_password: *//p' "${secrets}" 2>/dev/null |
		tr -d "\"'" | head -n 1)"
	if [ -z "${dm_password}" ]; then
		say "no ldap_admin_password in ${secrets}, so no view as Directory Manager"
		return
	fi
	password_file="$(mktemp)"
	printf '%s' "${dm_password}" >"${password_file}"
	local -a dm=(ldapsearch -x -LLL -H "${socket}" -D 'cn=Directory Manager' -y "${password_file}")
	say "suffixes of the server:"
	"${dm[@]}" -b cn=config '(objectClass=nsBackendInstance)' nsslapd-suffix 2>&1 |
		sed 's/^/##### seed-check:   /'
	say "entries with uid=seed* under ${base}:"
	"${dm[@]}" -b "${base}" '(uid=seed*)' dn objectClass userPassword 2>&1 |
		sed -E 's/^userPassword:: ?.*/userPassword: (base64, hidden)/; s/^(userPassword: \{[A-Za-z0-9_-]+\}).*/\1.../' |
		sed 's/^/##### seed-check:   /'
	say "all entries of ou=People,${base}:"
	"${dm[@]}" -b "ou=People,${base}" -s one dn 2>&1 | sed 's/^/##### seed-check:   /'
	rm -f "${password_file}"
}

check_user() {
	local uid="$1" password="$2" alias="$3" entry entry_rc who who_rc
	who="$(ldapwhoami -x -H "${socket}" \
		-D "uid=${uid},ou=People,${base}" -w "${password}" 2>&1)"
	who_rc=$?
	entry="$(ldapsearch -x -LLL -H "${socket}" \
		-D "uid=${uid},ou=People,${base}" -w "${password}" \
		-b "uid=${uid},ou=People,${base}" -s base 2>&1)"
	entry_rc=$?
	if ! grep -qi "^uid: ${uid}\$" <<<"${entry}"; then
		say "${uid}: FAILED to bind with the old password or to read the entry: ${entry}"
		say "${uid}: ldapwhoami rc ${who_rc}: ${who}"
		say "${uid}: ldapsearch rc ${entry_rc}, ${#entry} bytes of output"
		show_directory
		failed=1
		return
	fi
	say "${uid}: bind with the old password works"
	for class in kolabInetOrgPerson mailRecipient; do
		if grep -qi "^objectClass: ${class}\$" <<<"${entry}"; then
			say "${uid}: object class ${class} ok"
		else
			say "${uid}: object class ${class} MISSING"
			failed=1
		fi
	done
	if [ -n "${alias}" ]; then
		if grep -qi "^alias: ${alias}\$" <<<"${entry}"; then
			say "${uid}: alias ${alias} ok"
		else
			say "${uid}: alias ${alias} MISSING"
			failed=1
		fi
	fi
}

check_user seedalice 'SeedAlice-1' ""
check_user seedbob 'SeedBob-1' ""
exit "${failed}"
