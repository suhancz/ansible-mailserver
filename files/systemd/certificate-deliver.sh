#!/bin/bash
# Managed by Ansible. Copies the certificate and the key of a client from
# /etc/letsencrypt/certificates to the directory of the client below
# /etc/wireguard/clients, where the BindFS mounts show them to the user and
# WebDAV, the same way as the WireGuard configuration. The first name of the
# certificate is the argument; lego passes it in LEGO_CERT_DOMAIN when this
# script is the hook of a renewal.
# shellcheck disable=SC2154
set -u
# shellcheck source=/dev/null
. /etc/letsencrypt/certificate-renewal.conf
domain="${1:-${LEGO_CERT_DOMAIN:-}}"
certificates=/etc/letsencrypt/certificates
for entry in "${issue_certificates[@]}"; do
	id="${entry%%|*}"
	rest="${entry#*|}"
	dir="${rest%%|*}"
	read -r -a names <<<"${rest#*|}"
	if [ "${names[0]}" = "${domain}" ]; then
		install -d -m 0755 "${dir}"
		install -m 0644 "${certificates}/${domain}.crt" "${dir}/${id}.crt"
		install -m 0600 "${certificates}/${domain}.key" "${dir}/${id}.key"
		exit 0
	fi
done
echo "There is no client certificate for '${domain}'" >&2
exit 1
