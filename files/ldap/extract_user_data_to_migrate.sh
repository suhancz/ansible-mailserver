#!/usr/bin/env bash
set -euo pipefail
umask 077

workdir=$(mktemp -d /var/tmp/mailserver-migration.XXXXXXXX)
trap 'rm -rf -- "$workdir"' EXIT

awk -F: '$3 >= 1000 && $3 != 65534' /etc/passwd >"$workdir/passwd.mig"
awk -F: '$3 >= 1000 && $3 != 65534' /etc/group >"$workdir/group.mig"
awk -F: 'FILENAME == ARGV[1] { users[$1] = 1; next } $1 in users' \
    "$workdir/passwd.mig" /etc/shadow >"$workdir/shadow.mig"
cat /etc/gshadow >"$workdir/gshadow.mig"

for file in passwd.mig group.mig shadow.mig gshadow.mig; do
    mv -fT -- "$workdir/$file" "/var/tmp/$file"
done
