#!/bin/bash
# Issues a certificate for two names from the ACME server in $1 with lego
# (dns-01, like the role) and checks the subject the way Let's Encrypt issues
# it: the Common Name is one of the names, and both names are in the Subject
# Alternative Names. lego publishes the TXT records of the challenge through the
# management API of chall-test-srv, the test DNS server of Boulder, at the URL
# in $2. Usage: boulder_subject.sh DIRECTORY CHALLSRV_URL
set -euo pipefail

directory="${1:?directory URL}"
challsrv="${2:?management URL of chall-test-srv}"
suffix="$(date +%s)"
# Not under example.com: the linter of Boulder (certlint, in pkimetal) refuses
# a certificate for a name under an example domain, and the test DNS server of
# Boulder answers for every name.
main="ci${suffix}.mailserver-ci.org"
other="www.ci${suffix}.mailserver-ci.org"
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

# The hook of the exec provider of lego: present|cleanup [--] FQDN VALUE. The
# host name needs the final dot that chall-test-srv expects.
hook="${work}/dns-hook.sh"
cat >"${hook}" <<'HOOK'
#!/bin/bash
set -euo pipefail
action="$1"
shift
if [[ "${1:-}" == -- ]]; then
	shift
fi
fqdn="$1"
case "${fqdn}" in
*.) ;;
*) fqdn="${fqdn}." ;;
esac
case "${action}" in
present)
	curl -fsS -d "{\"host\":\"${fqdn}\",\"value\":\"$2\"}" "${CHALLSRV}/set-txt"
	;;
cleanup)
	curl -fsS -d "{\"host\":\"${fqdn}\"}" "${CHALLSRV}/clear-txt"
	;;
esac
HOOK
chmod +x "${hook}"
export EXEC_PATH="${hook}" CHALLSRV="${challsrv}"

# lego runs on the host (the Docker image failed to mount the temporary
# directory). The wait replaces the check of the TXT records, which would need
# the DNS port of chall-test-srv.
# lego v5: --enable-cn puts the Common Name in the request (v5 leaves it out
# by default), as the role does
lego run --server "${directory}" --accept-tos --email ci@letsencrypt.org \
	--path "${work}" -d "${main}" -d "${other}" --enable-cn \
	--dns exec --dns.propagation.wait 5s

crt="${work}/certificates/${main}.crt"
subject="$(openssl x509 -noout -subject -nameopt RFC2253 -in "${crt}")"
names="$(openssl x509 -noout -ext subjectAltName -in "${crt}")"
echo "${subject}"
echo "${names}"

grep -qx "subject=CN=${main}" <<<"${subject}"
grep -q "DNS:${main}" <<<"${names}"
grep -q "DNS:${other}" <<<"${names}"
echo 'Boulder issued a certificate with a Common Name'
