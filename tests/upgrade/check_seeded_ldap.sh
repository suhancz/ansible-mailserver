#!/usr/bin/env bash
# Checks the users of tests/upgrade/seed_ldap.sh in the directory server that
# setup-kolab made. It runs in the container after the new role was applied.
# A bind as the user with the old password proves that the password hash was
# kept, and the entry must have the Kolab object classes.
#
# Usage: check_seeded_ldap.sh DOMAIN [HOST]
set -uo pipefail

domain="${1:?usage: check_seeded_ldap.sh DOMAIN [HOST]}"
host="${2:-testhost}"
base="dc=${domain//./,dc=}"
socket="ldapi://%2Frun%2Fslapd-${host}.socket"
failed=0

say() {
	echo "##### seed-check: $*"
}

check_user() {
	local uid="$1" password="$2" alias="$3" entry
	entry="$(ldapsearch -x -LLL -H "${socket}" \
		-D "uid=${uid},ou=People,${base}" -w "${password}" \
		-b "uid=${uid},ou=People,${base}" -s base 2>&1)"
	if ! grep -qi "^uid: ${uid}\$" <<<"${entry}"; then
		say "${uid}: FAILED to bind with the old password or to read the entry: ${entry}"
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
