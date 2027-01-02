#!/usr/bin/env bash
# Print the newest backup archive of a service (the one that ls -t lists
# first), for the play tests/backups_functional.yml.
# Usage: newest_archive.sh DIRECTORY [SUFFIX]
# SUFFIX is the end of the file name, .tar.bz2 when it is not given.
set -euo pipefail

dir=$1
suffix=${2:-.tar.bz2}
newest=

for file in "${dir}"/*"${suffix}"; do
	[[ -e ${file} ]] || continue
	if [[ -z ${newest} || ${file} -nt ${newest} ]]; then
		newest=${file}
	fi
done

if [[ -z ${newest} ]]; then
	echo "no archive ending in ${suffix} in ${dir}" >&2
	exit 1
fi

# No trailing newline: the play uses the output as a path
printf '%s' "${newest}"
