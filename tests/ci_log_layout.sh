#!/usr/bin/env bash
# Put the log files of a directory into the folders of the ci-results branch.
# Usage: ci_log_layout.sh SOURCE_DIR
# Run it before tests/publish_ci_log.sh. A log of the top level of SOURCE_DIR
# moves to <folder>/<name>.log, where the folder is the test category and the
# name has no test- prefix, for example:
#   test-acme.log                    -> acme/acme.log
#   test-container-el9.log           -> container-el9/container-el9.log
#   test-ssh-backups-functional.log  -> systemd-ssh/backups-functional.log
#   test-backups-functional.log      -> systemd/backups-functional.log
#   test-vpn-routing.log             -> vpn/routing.log
#   test-users.log                   -> unit/users.log
#   probe-kolab_fresh_install.log    -> probes/kolab_fresh_install.log
#   kolab-patches.log                -> probes/kolab-patches.log
# lint.log stays at the top and the files of subfolders (lint/) stay where
# they are. A name that no rule knows stays where it is.
set -eu

dir="${1:?usage: ci_log_layout.sh SOURCE_DIR}"

for file in "$dir"/*.log; do
	[ -f "$file" ] || continue
	base="$(basename "$file" .log)"
	case "$base" in
	test-ssh-*)
		folder=systemd-ssh
		stem="${base#test-ssh-}"
		;;
	test-backup-before-deploy | test-backup-restore-* | test-backups-functional | test-restore-after-deploy)
		folder=systemd
		stem="${base#test-}"
		;;
	test-container-certificate-reload)
		folder=container
		stem=certificate-reload
		;;
	test-container | test-container-el9 | test-acme | test-sssd | test-pdns-recursor | test-postfix-config | test-manticore-dropin | test-systemd-hardening)
		stem="${base#test-}"
		folder="$stem"
		;;
	test-spamassassin-lint-*)
		folder=spamassassin-lint
		stem="${base#test-spamassassin-lint-}"
		;;
	test-vpn-*)
		folder=vpn
		stem="${base#test-vpn-}"
		;;
	probe-*)
		folder=probes
		stem="${base#probe-}"
		;;
	kolab-patches)
		folder=probes
		stem="$base"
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

# The diagnosis that tests/container_deploy.sh prints on a failure has lines
# "##### acme-<topic>: " (dns, boulder, host). They move to their own file
# <name>.<topic>.log next to the log, so that the log of the run stays short and
# every file is small enough to read whole. The log keeps the other lines and
# one line that says where the rest went.
for file in "$dir"/*/*.log; do
	[ -f "$file" ] || continue
	grep -q '^##### acme-[a-z]*: ' "$file" || continue
	# A file of a topic that an earlier run made is not split again
	case "$file" in *.dns.log | *.boulder.log | *.host.log) continue ;; esac
	stem="${file%.log}"
	topics="$(grep -o '^##### acme-[a-z]*: ' "$file" | sed 's/^##### acme-//; s/: $//' | sort -u)"
	for topic in $topics; do
		grep "^##### acme-${topic}: " "$file" >"${stem}.${topic}.log"
	done
	grep -v '^##### acme-[a-z]*: ' "$file" >"${file}.rest" || true
	echo "##### diagnosis: in $(basename "$stem").<topic>.log, topics: $(echo "$topics" | tr '\n' ' ')" >>"${file}.rest"
	mv "${file}.rest" "$file"
done
