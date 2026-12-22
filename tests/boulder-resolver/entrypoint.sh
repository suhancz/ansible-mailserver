#!/bin/sh
# Writes the configuration of Unbound from the environment and starts it in
# the foreground. The container tests start it on the network of the test; the
# validators of Boulder ask it over DNS over HTTPS (port 443, /dns-query).
#   RESOLVER_IP  the address that Unbound listens on
#   UPSTREAM_IP  the DNS service of the role (DNSDist), asked on port 53; it
#                sees this resolver as a public source, so the authoritative
#                server answers
#   ZONES        the zones of the test, separated by spaces
# The files /conf/cert.pem and /conf/key.pem are the certificate for
# RESOLVER_IP, which the validators of Boulder trust.
#
# The TLDs of the zones are local zones with an apex and no records of the
# types that a CA asks for, so that the CAA lookup of a TLD gets an empty
# answer, as it does on the Internet. The zones of the test are served by the
# role: Unbound asks UPSTREAM_IP for them.
set -eu
: "${RESOLVER_IP:?}" "${UPSTREAM_IP:?}" "${ZONES:?}"
conf=/tmp/unbound.conf
{
	cat <<EOF
server:
    username: ""
    chroot: ""
    directory: "/tmp"
    pidfile: ""
    interface: ${RESOLVER_IP}@443
    interface: ${RESOLVER_IP}@53
    https-port: 443
    http-endpoint: "/dns-query"
    tls-service-key: "/conf/key.pem"
    tls-service-pem: "/conf/cert.pem"
    access-control: 0.0.0.0/0 allow
    do-ip6: no
    module-config: "iterator"
    qname-minimisation: no
    do-not-query-localhost: no
    cache-max-ttl: 5
    cache-max-negative-ttl: 5
    use-syslog: no
    log-queries: yes
    log-replies: yes
    verbosity: 1
EOF
	for tld in $(printf '%s\n' "${ZONES}" | tr -s '[:space:]' '\n' | sed 's/.*\.//' | sort -u); do
		cat <<EOF
    local-zone: "${tld}." transparent
    local-data: "${tld}. 60 IN SOA ns.nic.${tld}. hostmaster.nic.${tld}. 1 3600 600 86400 60"
    local-data: "${tld}. 60 IN NS ns.nic.${tld}."
EOF
	done
	for zone in ${ZONES}; do
		cat <<EOF
stub-zone:
    name: "${zone}."
    stub-addr: ${UPSTREAM_IP}@53
EOF
	done
} >"${conf}"
unbound-checkconf "${conf}"
exec unbound -d -c "${conf}"
