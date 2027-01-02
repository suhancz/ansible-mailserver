#!/bin/bash
# Managed by Ansible. Renews every certificate of this server with lego. The
# certificates, the resolver, the e-mail address and the ACME server are in
# /etc/letsencrypt/certificate-renewal.conf, which Ansible writes from
# templates/systemd/certificate-renewal.conf.j2. A failing certificate does
# not stop the others; the exit code is 1 if one failed, so that the service
# reports it. No OCSP Must-Staple extension is requested: Let's Encrypt
# rejects it since May 2025 and has no OCSP responders any more.
# shellcheck disable=SC2154
set -u
# shellcheck source=/dev/null
. /etc/letsencrypt/certificate-renewal.conf
failed=0
for entry in "${renewal_certificates[@]}"; do
	hook="${entry%%|*}"
	read -r -a names <<<"${entry#*|}"
	domains=()
	for name in "${names[@]}"; do
		domains+=(-d "${name}")
	done
	hook_args=()
	if [ -n "${hook}" ]; then
		hook_args=("--deploy-hook=${hook}")
	fi
	# lego v5: run renews a certificate that is due (the time is worked out
	# from the certificate and the ACME server) and does nothing before that;
	# the hook runs only when a certificate was issued or renewed
	/usr/local/bin/lego run --accept-tos --enable-cn \
		--dns.propagation.wait 10s --dns.timeout 4242 \
		--dns.resolvers "${renewal_resolver}" --email "${renewal_email}" \
		--dns pdns "${domains[@]}" --server "${renewal_server}" \
		--path /etc/letsencrypt --key-type RSA2048 \
		"${hook_args[@]}" || failed=1
done
exit "${failed}"
