#!/bin/bash
# Managed by Ansible. The lock of the allocation of user numbers
# (tasks/kolab/add_kolab_user.yml): one run of the role at a time reads the
# numbers that are in use and writes the entry that uses a new one, so that two
# runs do not give the same number to two users.
#
# Usage: numbers_lock.sh take|release
#   take     exit 0 if this run holds the lock now, exit 1 if another run holds it
#   release  remove the lock
#
# The lock is a directory: mkdir is atomic. A lock that is older than five
# minutes was left by a run that died; it is renamed (only one waiting run wins
# the rename) and a new lock is made.
# NUMBERS_LOCK sets another path, for the test of this script.
set -u
lock="${NUMBERS_LOCK:-/run/lock/ansible-mailserver-numbers.lock}"
case "${1:-}" in
take)
	if mkdir "${lock}" 2>/dev/null; then
		exit 0
	fi
	if [ -n "$(find "${lock}" -maxdepth 0 -mmin +5 2>/dev/null)" ]; then
		if mv "${lock}" "${lock}.stale.$$" 2>/dev/null; then
			rmdir "${lock}.stale.$$"
		fi
		mkdir "${lock}" 2>/dev/null && exit 0
	fi
	exit 1
	;;
release)
	rmdir "${lock}" 2>/dev/null
	exit 0
	;;
*)
	echo "Usage: numbers_lock.sh take|release" >&2
	exit 2
	;;
esac
