#!/bin/bash
# Managed by Ansible. Issues the certificates of the clients that do not exist
# yet or whose names changed (the list is issue_certificates in
# /etc/letsencrypt/certificate-renewal.conf). Let's Encrypt allows 50 new
# certificates per registered domain per week, so at most issue_limit
# certificates are issued in seven days, counting the ones that lego wrote in
# that time; the rest waits for the next run of the timer. A new certificate
# is delivered to the directory of its client with certificate-deliver. No OCSP
# Must-Staple extension is requested (Let's Encrypt rejects it since May 2025).
# shellcheck disable=SC2154
set -u
# shellcheck source=/dev/null
. /etc/letsencrypt/certificate-renewal.conf
certificates=/etc/letsencrypt/certificates
recent=$(find "${certificates}" -name '*.json' -mtime -7 | wc -l)
failed=0
for entry in "${issue_certificates[@]}"; do
	id="${entry%%|*}"
	rest="${entry#*|}"
	read -r -a names <<<"${rest#*|}"
	crt="${certificates}/${names[0]}.crt"
	if [ -e "${crt}" ]; then
		current=$(openssl x509 -in "${crt}" -noout -ext subjectAltName | grep -o 'DNS:[^, ]*' | sed 's/^DNS://' | sort | tr '\n' ' ')
		wanted=$(printf '%s\n' "${names[@]}" | sort | tr '\n' ' ')
		if [ "${current}" = "${wanted}" ]; then
			continue
		fi
	fi
	if [ "${recent}" -ge "${issue_limit}" ]; then
		echo "The limit of ${issue_limit} certificates in seven days is reached, ${id} waits for the next run"
		continue
	fi
	domains=()
	for name in "${names[@]}"; do
		domains+=(-d "${name}")
	done
	if /usr/bin/lego -a --dns.disable-cp=1 --dns-timeout 4242 \
		--dns.resolvers "${renewal_resolver}" --email "${renewal_email}" \
		--dns pdns "${domains[@]}" --server "${renewal_server}" \
		--path /etc/letsencrypt --key-type rsa2048 --pem run; then
		recent=$((recent + 1))
		/usr/local/sbin/certificate-deliver "${names[0]}" || failed=1
	else
		failed=1
	fi
done
exit "${failed}"
