#!/bin/bash
# Prints 1 when the path holds something that is worth a backup before a
# deploy, else 0 (tasks/backups/backup_before_deploy.yml runs it for the detect
# path of every service of vars/backup_services.yml).
# A path counts when it has
# - a file that no package owns (the data of the service, keys, mail), or
# - a file of a package that differs from the package (a configured service).
# A service that is only installed, like the one in a container image that
# holds the packages of the role, has neither, so there is nothing to back up
# or to stop. Only the first 200 files of the path are looked at: data that
# exists, exists in the first ones.
set -u

path="${1:?the path to look at}"

files="$(find "${path}" -type f 2>/dev/null | head -n 200)"
if [ -z "${files}" ]; then
	echo 0
	exit 0
fi

if printf '%s\n' "${files}" | xargs -d '\n' rpm -qf 2>&1 |
	grep -q 'is not owned by'; then
	echo 1
	exit 0
fi

mapfile -t packages < <(printf '%s\n' "${files}" |
	xargs -d '\n' rpm -qf --qf '%{NAME}\n' 2>/dev/null | sort -u)
if [ "${#packages[@]}" -gt 0 ] &&
	rpm -V "${packages[@]}" 2>/dev/null | grep -qF -- " ${path}"; then
	echo 1
else
	echo 0
fi
