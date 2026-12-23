#!/usr/bin/env bash
# Put the log files of a directory into the folders of the ci-results branch.
# Usage: ci_log_layout.sh SOURCE_DIR
# Run it before tests/publish_ci_log.sh. A log of the top level of SOURCE_DIR
# moves to <folder>/<name>.log, where the folder is the test category and the
# name has no test- prefix, for example:
#   test-container.log               -> container/container.log
#   test-backups-functional.log      -> systemd/backups-functional.log
#   test-users.log                   -> unit/users.log
#   probe-upgrade_baseline.log       -> probes/upgrade_baseline.log
# lint.log stays at the top and the files of subfolders (lint/) stay where
# they are. A name that no rule knows stays where it is.
set -eu

dir="${1:?usage: ci_log_layout.sh SOURCE_DIR}"

for file in "$dir"/*.log; do
	[ -f "$file" ] || continue
	base="$(basename "$file" .log)"
	case "$base" in
	test-backup-before-deploy | test-backup-restore-* | test-backups-functional | test-restore-after-deploy | test-backup-templates)
		folder=systemd
		stem="${base#test-}"
		;;
	test-acme | test-pdns-recursor)
		folder=container
		stem="${base#test-}"
		;;
	test-container | test-container-certificate-reload)
		folder=container
		stem="${base#test-container}"
		stem="${stem#-}"
		stem="${stem:-container}"
		;;
	probe-*)
		folder=probes
		stem="${base#probe-}"
		;;
	test-*)
		folder=unit
		stem="${base#test-}"
		;;
	*) continue ;;
	esac
	mkdir -p "$dir/$folder"
	mv "$file" "$dir/$folder/$stem.log"
done
