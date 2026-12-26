#!/usr/bin/env bash
# Puts users into the directory server of the 2.x machine of the upgrade test.
# Its directory has no entry at all (the export of the first upgrade runs was
# empty), so the conversion and the load of kolab/legacy_ldap_dump.yml and
# kolab/legacy_ldap_restore.yml would never see data. It runs in the container
# of the 2.x machine, before the new role is applied.
#
# Usage: seed_ldap.sh DOMAIN [HOST]
#
# The 2.x directory does not know the object class inetLocalMailRecipient (the
# first run of this seed failed with "unknown object class"), and it has no
# Kolab classes; the entries are plain inetOrgPerson entries, and the
# conversion must add kolabInetOrgPerson and mailRecipient. The rename of the
# old address attributes to alias is covered by tests/test_ldap_to_kolab.py.
# tests/upgrade/check_seeded_ldap.sh reads the result.
set -euo pipefail

domain="${1:?usage: seed_ldap.sh DOMAIN [HOST]}"
host="${2:-testhost}"
base="dc=${domain//./,dc=}"
socket="ldapi://%2Frun%2Fslapd-${host}.socket"
secrets=/var/lib/mailserver-state/secrets.yml

dm_password="$(sed -n 's/^ldap_admin_password: *//p' "${secrets}" |
	tr -d "\"'" | head -n 1)"
if [ -z "${dm_password}" ]; then
	echo '##### seed-ldap: no ldap_admin_password in the state volume' >&2
	exit 1
fi

if ! command -v ldapadd >/dev/null 2>&1; then
	dnf -y install openldap-clients >/dev/null
fi

for _ in $(seq 1 30); do
	systemctl is-active --quiet "dirsrv@${host}" && break
	sleep 2
done
systemctl is-active --quiet "dirsrv@${host}"

password_file="$(mktemp)"
ldif_file="$(mktemp)"
trap 'rm -f "${password_file}" "${ldif_file}"' EXIT
umask 077
printf '%s' "${dm_password}" >"${password_file}"

# {SSHA} of the test password, so that a bind with it proves that the hash
# came through the conversion and the load
ssha() {
	python3 - "$1" <<'PY'
import base64
import hashlib
import sys

salt = b"seedsalt"
digest = hashlib.sha1(sys.argv[1].encode() + salt).digest()
print("{SSHA}" + base64.b64encode(digest + salt).decode())
PY
}

cat >"${ldif_file}" <<EOF
dn: ${base}
objectClass: top
objectClass: domain
dc: ${domain%%.*}

dn: ou=People,${base}
objectClass: top
objectClass: organizationalUnit
ou: People

dn: uid=seedalice,ou=People,${base}
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: seedalice
cn: Seed Alice
sn: Alice
mail: seedalice@${domain}
userPassword: $(ssha 'SeedAlice-1')

dn: uid=seedbob,ou=People,${base}
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: seedbob
cn: Seed Bob
sn: Bob
mail: seedbob@${domain}
userPassword: $(ssha 'SeedBob-1')
EOF

ldapadd -x -H "${socket}" -D 'cn=Directory Manager' -y "${password_file}" \
	-f "${ldif_file}"

count="$(ldapsearch -x -LLL -H "${socket}" -D 'cn=Directory Manager' \
	-y "${password_file}" -b "${base}" '(uid=seed*)' uid | grep -c '^uid:')"
echo "##### seed-ldap: ${count} seeded users in ${base}"
[ "${count}" -eq 2 ]

# The users of tests/upgrade/extra_vars.yml have local accounts on a real 2.x
# server, like the ones that tests/container_deploy.sh makes. The role takes
# their numbers and chgrp of the FTP directories needs the group of each name
# (the first run failed with "failed to look up group agnes").
for local_user in alice agnes; do
	id "${local_user}" >/dev/null 2>&1 || useradd -m "${local_user}"
done
echo '##### seed-ldap: local accounts alice and agnes'
