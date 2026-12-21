#!/bin/bash
# Issues a certificate for two names from the ACME server in $1 with lego
# (http-01 on the port $2 of this host) and checks the subject the way Let's
# Encrypt issues it: the Common Name is one of the names, and both names are
# in the Subject Alternative Names. Usage: boulder_subject.sh DIRECTORY PORT
set -euo pipefail

directory="${1:?directory URL}"
port="${2:?http-01 port}"
suffix="$(date +%s)"
main="ci${suffix}.example.com"
other="www.ci${suffix}.example.com"
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

# lego runs on the host (the Docker image failed to mount the temporary
# directory); it answers the http-01 challenge on the port of the host
lego --server "${directory}" --accept-tos --email ci@letsencrypt.org \
	--path "${work}" --domains "${main}" --domains "${other}" \
	--http --http.port ":${port}" run

crt="${work}/certificates/${main}.crt"
subject="$(openssl x509 -noout -subject -nameopt RFC2253 -in "${crt}")"
names="$(openssl x509 -noout -ext subjectAltName -in "${crt}")"
echo "${subject}"
echo "${names}"

grep -qx "subject=CN=${main}" <<<"${subject}"
grep -q "DNS:${main}" <<<"${names}"
grep -q "DNS:${other}" <<<"${names}"
echo 'Boulder issued a certificate with a Common Name'
