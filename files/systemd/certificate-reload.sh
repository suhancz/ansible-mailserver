#!/bin/bash
# Managed by Ansible. Makes the services use the renewed main certificate. It
# is the hook of the renewal of that certificate (see
# /etc/letsencrypt/certificate-renewal.conf), and the deploy run calls it after
# a new certificate. lego passes the files in LEGO_CERT_PATH and
# LEGO_CERT_KEY_PATH; without them the files of the first name of the main
# certificate are used.
# - The directory server keeps its certificate in its own NSS database. The
#   instance is stopped, gets the key, the certificate and the CA of Let's
#   Encrypt, and starts again. The database is copied first and put back if the
#   import fails, because a server with TLS on and without a certificate does
#   not start.
# - Apache, Postfix, Cyrus IMAP and Kolab read the files: a unit that supports
#   it reloads, the others restart. A unit that does not exist or does not run
#   is skipped.
# The exit code is 1 if a step failed, so that the renewal reports it.
# shellcheck disable=SC2154
set -u
# shellcheck source=/dev/null
. /etc/letsencrypt/certificate-renewal.conf
certificates=/etc/letsencrypt/certificates
domain="${LEGO_CERT_DOMAIN:-${1:-${renewal_main_name}}}"
cert="${LEGO_CERT_PATH:-${certificates}/${domain}.crt}"
key="${LEGO_CERT_KEY_PATH:-${certificates}/${domain}.key}"
issuer="${cert%.crt}.issuer.crt"
instance="${directory_instance:-}"
instance_dir="/etc/dirsrv/slapd-${instance}"
failed=0

backup_nss() {
	local file
	for file in "${instance_dir}"/cert*.db "${instance_dir}"/key*.db \
		"${instance_dir}/secmod.db" "${instance_dir}/pkcs11.txt"; do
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

import_directory_certificate() {
	# dsctl asks for a confirmation on stdin before it removes a certificate;
	# without an answer it stops with "EOF when reading a line" and removes nothing
	printf 'Yes I am sure\n' | run_step dsctl "${instance}" tls remove-cert Server-Cert || true
	printf 'Yes I am sure\n' | run_step dsctl "${instance}" tls remove-cert Lets-Encrypt-issuer || true
	run_step dsctl "${instance}" tls import-ca "${issuer}" Lets-Encrypt-issuer &&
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
		echo "--- diagnostics: last crash"
		coredumpctl --no-pager list 2>&1 | tail -n 3
		echo "--- diagnostics: details of the last crash (coredumpctl info)"
		coredumpctl --no-pager info -1 2>&1 | head -n 40
	} >&2 || true
}

update_directory_server() {
	backup="$(mktemp -d)"
	leaf="$(mktemp)"
	# The file of lego has the certificate and the chain; the server wants the
	# certificate alone, and the CA is imported on its own
	if ! openssl x509 -in "${cert}" -out "${leaf}"; then
		echo "The certificate ${cert} cannot be read" >&2
		rm -rf "${backup}" "${leaf}"
		return 1
	fi
	if ! backup_nss || ! systemctl stop "dirsrv@${instance}"; then
		rm -rf "${backup}" "${leaf}"
		return 1
	fi
	local status=0
	if ! import_directory_certificate; then
		echo "--- diagnostics: certificates and keys of the NSS database after the failed import" >&2
		certutil -L -d "sql:${instance_dir}" >&2 || true
		certutil -K -d "sql:${instance_dir}" -f "${instance_dir}/pwdfile.txt" >&2 || true
		echo "The import failed, the old certificate database is put back" >&2
		cp -a "${backup}/." "${instance_dir}/"
		status=1
	fi
	if ! systemctl start "dirsrv@${instance}"; then
		status=1
		journalctl -u "dirsrv@${instance}" -n 30 --no-pager >&2 || true
		diagnose_directory_server
	fi
	rm -rf "${backup}" "${leaf}"
	return "${status}"
}

reload_unit() {
	local unit="$1"
	if systemctl cat "${unit}.service" >/dev/null 2>&1 &&
		systemctl is-active --quiet "${unit}"; then
		systemctl try-reload-or-restart "${unit}" || failed=1
	fi
}

if [ -n "${instance}" ] && [ -d "${instance_dir}" ]; then
	update_directory_server || failed=1
else
	echo "No directory server instance '${instance}', its certificate stays"
fi
for unit in httpd postfix cyrus-imapd kolabd; do
	reload_unit "${unit}"
done
exit "${failed}"
