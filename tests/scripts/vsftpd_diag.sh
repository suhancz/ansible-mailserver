#!/usr/bin/env bash
# Show the FTP tree of the user and the content of the newest vsftpd archive,
# for the message of a failed check in tests/backup_restore_vsftpd.yml.
# Usage: vsftpd_diag.sh FTP_DIRECTORY BACKUP_DIRECTORY
set -u

ftp_dir=$1
backup_dir=$2
newest=

ls -laR "${ftp_dir}"

for file in "${backup_dir}"/*.tar.bz2; do
	[[ -e ${file} ]] || continue
	if [[ -z ${newest} || ${file} -nt ${newest} ]]; then
		newest=${file}
	fi
done

if [[ -n ${newest} ]]; then
	tar -tvf "${newest}"
fi
