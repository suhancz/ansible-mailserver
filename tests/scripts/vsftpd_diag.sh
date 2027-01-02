#!/usr/bin/env bash
# Show the FTP tree of the user and the content of the newest vsftpd archive,
# for the message of a failed check in tests/backup_restore_vsftpd.yml.
# Usage: vsftpd_diag.sh FTP_DIRECTORY [ARCHIVE]
set -u

ftp_dir=$1
archive=${2:-}

ls -laR "${ftp_dir}"

if [[ -n ${archive} ]]; then
	tar -tvf "${archive}"
fi
