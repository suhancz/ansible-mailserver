#!/bin/bash
# Managed by Ansible. Makes the services use the renewed main certificate. It
# is the hook of the renewal of that certificate (see
# /etc/letsencrypt/certificate-renewal.conf), and the deploy run calls it after
# a new certificate. lego v5 passes the files in LEGO_HOOK_CERT_PATH and
# LEGO_HOOK_CERT_KEY_PATH (and the name in LEGO_HOOK_CERT_NAME); without them
# the files of the first name of the main certificate are used. The script
# makes the bundle <name>.pem (key and certificate) first, which lego v5 does
# not write.
# - The directory server keeps its certificate in its own NSS database. The
#   instance is stopped, gets the key, the certificate and the CA certificates
#   of the issuer file (each one on its own, the intermediate and the root, if
#   the file has both), and starts again. The database is copied first and put
#   back if the import fails, because a server with TLS on and without a
#   certificate does not start.
# - Apache, Postfix, Cyrus IMAP and Kolab read the files: a unit that supports
#   it reloads, the others restart. A unit that does not exist or does not run
#   is skipped.
# The exit code is 1 if a step failed, so that the renewal reports it. All
# messages are also kept in /var/log/certificate-reload.log.
# shellcheck disable=SC2154
set -u
# shellcheck source=/dev/null
. /etc/letsencrypt/certificate-renewal.conf
certificates=/etc/letsencrypt/certificates
domain="${LEGO_HOOK_CERT_NAME:-${1:-${renewal_main_name}}}"
cert="${LEGO_HOOK_CERT_PATH:-${certificates}/${domain}.crt}"
key="${LEGO_HOOK_CERT_KEY_PATH:-${certificates}/${domain}.key}"
issuer="${cert%.crt}.issuer.crt"
pem="${cert%.crt}.pem"
instance="${directory_instance:-}"
instance_dir="/etc/dirsrv/slapd-${instance}"
failed=0

# The output of a failed Ansible task is cut in the CI log, so everything on
# stderr is also kept in a file that can be read in full
log=/var/log/certificate-reload.log
exec 2> >(tee -a "${log}" >&2)
echo "--- certificate-reload: $(date -u '+%F %T') UTC, certificate ${cert}, instance '${instance}'" >&2

# lego v4 wrote the bundle <name>.pem (the key and the certificate with its
# chain in one file) with --pem; v5 is run without it, and Apache, Postfix,
# Cyrus IMAP, Kolab and the FTP server read that file, so it is made here
# before any service is touched. Mode u=rw,go= as before; written beside the
# file and moved, so that a reader never sees half of it.
if [ -r "${cert}" ] && [ -r "${key}" ]; then
	if ! (umask 077 && cat "${key}" "${cert}" >"${pem}.new") ||
		! mv -f "${pem}.new" "${pem}"; then
		echo "Cannot make ${pem}" >&2
		failed=1
	fi
else
	echo "${cert} or ${key} cannot be read" >&2
	failed=1
fi

backup_nss() {
	local file
	for file in "${instance_dir}"/cert*.db "${instance_dir}"/key*.db \
		"${instance_dir}/secmod.db" "${instance_dir}/pkcs11.txt" \
		"${instance_dir}/dse.ldif"; do
		if [ -e "${file}" ]; then
			cp -a "${file}" "${backup}/" || return 1
		fi
	done
}

# Runs one command of the import and says how it ended, so that the log shows
# which of the commands printed the error that follows it
run_step() {
	local status=0
	echo "--- step: $*" >&2
	"$@" || status=$?
	echo "--- step: exit ${status}" >&2
	return "${status}"
}

# The symmetric keys of the attribute encryption of every backend (the entries
# cn=AES and cn=3DES under cn=encrypted attribute keys in dse.ldif) are wrapped
# with the public key of the server certificate. A new certificate has a new
# key pair, so the server cannot unwrap them and logs "attrcrypt_unwrap_key -
# Failed to unwrap key for cipher AES" and "All prepared ciphers are not
# available" at every start. Without encrypted attributes nothing is lost: the
# stale key entries go (the server is stopped) and the server makes new ones
# with the new certificate. With a configured attribute (an entry under
# cn=encrypted attributes) the old keys are the only way to read the data, so
# they stay. LDIF lines are folded: a line that starts with a space continues
# the line before it.
drop_stale_encryption_keys() {
	local file="$1" out count
	[ -f "${file}" ] || return 0
	if awk 'BEGIN { RS = "" } { u = tolower($0); gsub(/\n /, "", u); if (u ~ /(^|\n)dn: cn=[^,]+,cn=encrypted attributes,/) found = 1 } END { exit !found }' "${file}"; then
		echo "Attributes are encrypted in ${file}: the keys of the attribute encryption stay" >&2
		return 0
	fi
	count="$(awk 'BEGIN { RS = "" } { u = tolower($0); gsub(/\n /, "", u); if (u ~ /^dn: cn=(aes|3des),cn=encrypted attribute keys,/) n++ } END { print n + 0 }' "${file}")" || return 0
	[ "${count}" -gt 0 ] || return 0
	out="$(mktemp)" || return 0
	if awk 'BEGIN { RS = ""; ORS = "\n\n" } { u = tolower($0); gsub(/\n /, "", u); if (u ~ /^dn: cn=(aes|3des),cn=encrypted attribute keys,/) next; print }' "${file}" >"${out}"; then
		# cat keeps the owner, the mode and the SELinux label of the file
		cat "${out}" >"${file}" && echo "--- step: ${count} stale keys of the attribute encryption removed from ${file}" >&2
	fi
	rm -f "${out}"
	return 0
}

describe_certificate() {
	echo "--- certificate: $1" >&2
	openssl x509 -noout -subject -issuer -dates -in "$1" >&2 || true
}

# The nicknames that an earlier run gave to the certificates of the issuer file
issuer_nicknames() {
	certutil -L -d "sql:${instance_dir}" 2>/dev/null |
		awk '/^Lets-Encrypt-issuer/ {print $1}'
}

# The issuer file of lego has the intermediate and may have more certificates.
# Every one is imported on its own, so that the chain of the server certificate
# can be built from the database.
import_issuers() {
	local index=0 file nickname
	awk -v dir="${chain}" '/-----BEGIN CERTIFICATE-----/ {n++} n {print > (dir "/issuer-" n ".pem")}' "${issuer}" || return 1
	for file in "${chain}"/issuer-*.pem; do
		if [ ! -e "${file}" ]; then
			echo "No certificate in ${issuer}" >&2
			return 1
		fi
		index=$((index + 1))
		nickname=Lets-Encrypt-issuer
		if [ "${index}" -gt 1 ]; then
			nickname="Lets-Encrypt-issuer-${index}"
		fi
		describe_certificate "${file}"
		run_step dsctl "${instance}" tls import-ca "${file}" "${nickname}" || return 1
	done
}

import_directory_certificate() {
	local nickname nicknames=(Lets-Encrypt-issuer)
	mapfile -t -O 1 nicknames < <(issuer_nicknames | grep -vx 'Lets-Encrypt-issuer')
	# dsctl asks for a confirmation on stdin before it removes a certificate;
	# without an answer it stops with "EOF when reading a line" and removes nothing
	printf 'Yes I am sure\n' | run_step dsctl "${instance}" tls remove-cert Server-Cert || true
	for nickname in "${nicknames[@]}"; do
		printf 'Yes I am sure\n' | run_step dsctl "${instance}" tls remove-cert "${nickname}" || true
	done
	describe_certificate "${leaf}"
	import_issuers &&
		run_step dsctl "${instance}" tls import-server-key-cert "${leaf}" "${key}"
}

# What a failed start of the directory server leaves to look at: the error
# log, the certificates and the keys of the NSS database (names and flags, no
# secrets; the password file is only passed to certutil), the server
# certificate and the last crash. Every command may fail; nothing here changes
# the result.
diagnose_directory_server() {
	{
		echo "--- diagnostics: error log of the directory server (last 30 lines)"
		tail -n 30 "/var/log/dirsrv/slapd-${instance}/errors" 2>&1
		echo "--- diagnostics: certificates of the NSS database"
		certutil -L -d "sql:${instance_dir}" 2>&1
		echo "--- diagnostics: keys of the NSS database"
		certutil -K -d "sql:${instance_dir}" -f "${instance_dir}/pwdfile.txt" 2>&1
		echo "--- diagnostics: files of the instance"
		ls -l "${instance_dir}" 2>&1
		echo "--- diagnostics: server certificate"
		dsctl "${instance}" tls show-server-cert 2>&1 | head -n 25
		echo "--- diagnostics: subject and names of the new certificate (an empty subject crashes ns-slapd, 389ds issue 4947)"
		openssl x509 -noout -subject -ext subjectAltName -in "${leaf}" 2>&1
		echo "--- diagnostics: kernel messages about ns-slapd"
		{ dmesg 2>&1 || journalctl -k --no-pager 2>&1; } | grep -i -e segfault -e ns-slapd | tail -n 5
		echo "--- diagnostics: ns-slapd in the foreground with function trace (last 40 lines, 20 s)"
		timeout 20 ns-slapd -D "${instance_dir}" -d 1 2>&1 | tail -n 40
		echo "--- diagnostics: last crash"
		coredumpctl --no-pager list 2>&1 | tail -n 3
		echo "--- diagnostics: details of the last crash (coredumpctl info)"
		coredumpctl --no-pager info -1 2>&1 | head -n 40
	} >&2 || true
}

update_directory_server() {
	backup="$(mktemp -d)"
	chain="$(mktemp -d)"
	leaf="$(mktemp)"
	# The file of lego has the certificate and the chain; the server wants the
	# certificate alone, and the CA is imported on its own
	if ! openssl x509 -in "${cert}" -out "${leaf}"; then
		echo "The certificate ${cert} cannot be read" >&2
		rm -rf "${backup}" "${chain}" "${leaf}"
		return 1
	fi
	# 389-ds of EL8 crashes on a certificate with an empty subject (389ds issue
	# 4947; NSS does not support it). A certificate with only Subject
	# Alternative Names is valid, so it is used by the other services, and the
	# directory server keeps the certificate it has.
	if [ -z "$(openssl x509 -noout -subject -nameopt RFC2253 -in "${leaf}" | sed -e 's/^subject=//')" ]; then
		echo "The certificate ${cert} has an empty subject, which the directory server cannot use (389ds issue 4947): the directory server keeps its certificate" >&2
		rm -rf "${backup}" "${chain}" "${leaf}"
		return 0
	fi
	if ! backup_nss || ! systemctl stop "dirsrv@${instance}"; then
		rm -rf "${backup}" "${chain}" "${leaf}"
		return 1
	fi
	local status=0
	if ! import_directory_certificate; then
		echo "--- diagnostics: certificates and keys of the NSS database after the failed import" >&2
		certutil -L -d "sql:${instance_dir}" >&2 || true
		certutil -K -d "sql:${instance_dir}" -f "${instance_dir}/pwdfile.txt" >&2 || true
		echo "--- diagnostics: verification of Server-Cert in the NSS database" >&2
		certutil -V -n Server-Cert -u V -e -d "sql:${instance_dir}" >&2 || true
		echo "The import failed, the old certificate database is put back" >&2
		cp -a "${backup}/." "${instance_dir}/"
		status=1
	else
		drop_stale_encryption_keys "${instance_dir}/dse.ldif"
	fi
	if ! systemctl start "dirsrv@${instance}"; then
		status=1
		journalctl -u "dirsrv@${instance}" -n 30 --no-pager >&2 || true
		diagnose_directory_server
		# A directory server that does not start is worse than one with the old
		# certificate: put the old database back and start it again. The
		# exit code stays 1, so that the renewal reports the failure.
		echo "The directory server does not start with the new certificate, the old certificate database is put back" >&2
		systemctl stop "dirsrv@${instance}" >&2 || true
		cp -a "${backup}/." "${instance_dir}/" || true
		systemctl reset-failed "dirsrv@${instance}" >&2 || true
		systemctl start "dirsrv@${instance}" >&2 ||
			journalctl -u "dirsrv@${instance}" -n 30 --no-pager >&2 || true
	fi
	rm -rf "${backup}" "${chain}" "${leaf}"
	return "${status}"
}

reload_unit() {
	local unit="$1"
	if systemctl cat "${unit}.service" >/dev/null 2>&1 &&
		systemctl is-active --quiet "${unit}"; then
		if ! systemctl try-reload-or-restart "${unit}"; then
			failed=1
			echo "--- ${unit} did not reload or restart" >&2
			systemctl status "${unit}" --no-pager -l -n 15 >&2 || true
			journalctl -u "${unit}" -n 20 --no-pager >&2 || true
		fi
	fi
}

if [ -n "${instance}" ] && [ -d "${instance_dir}" ]; then
	update_directory_server || failed=1
else
	echo "No directory server instance '${instance}', its certificate stays"
fi
# Cyrus IMAP reads the certificate and the key as the user cyrus in every imaps
# process, so the new files need the grant that tasks/security/ssl.yml gives to
# the files of the deploy run. Without that user there is nothing to do.
grant_cyrus() {
	local file
	if ! getent passwd cyrus >/dev/null 2>&1; then
		return 0
	fi
	if ! command -v setfacl >/dev/null 2>&1; then
		echo "setfacl is missing, Cyrus IMAP cannot read the new certificate" >&2
		return 1
	fi
	setfacl -m u:cyrus:x "$(dirname "${cert}")" || return 1
	for file in "${cert}" "${cert%.crt}.pem" "${key}"; do
		if [ -e "${file}" ]; then
			setfacl -m u:cyrus:r "${file}" || return 1
		fi
	done
}

grant_cyrus || failed=1
for unit in httpd postfix cyrus-imapd kolabd guam; do
	reload_unit "${unit}"
done
exit "${failed}"
