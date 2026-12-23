#!/bin/bash
# Full build of the 2.x role in a container: deploys the role in the image of
# the Dockerfile with Pebble as the ACME server, and checks the services after
# the configuration. Never run this on a real server. Run it from the root of
# the repository, with Docker, after building the image:
#   docker build -t ansible-mailserver:ci . && bash tests/container_deploy.sh
#
# The certificates come from Pebble, the ACME test server of Let's Encrypt, in
# a second container on a Docker network with fixed addresses: the test
# domains cannot pass the validation of a real ACME server. Pebble validates
# the dns-01 challenge against the PowerDNS of the test container (-dnsserver)
# and lego trusts the Pebble CA (lego_ca_certificates). The CA file is copied
# into the container before it starts.
#
# Lines that start with "##### " are events of the log (tests/ci_log_to_json.py).
# A line "##### name: FAILED ..." is a failed check; it is also in the summary
# at the top of the JSON file of the log.
#
# With the argument acme the script runs only the part of the role that issues
# the certificates (the tags os, mariadb, dns and ssl, MAILSERVER_TAGS of
# docker/mailserver-converge.sh) and checks that Pebble issued the certificate
# (job "ACME test" of .github/workflows/full-build.yml). It is much shorter
# than the full build, so a failure of the ACME part shows early and alone.
#
# With the argument recursor the script runs only the part of the role that sets
# up the DNS service (the tags os, mariadb and dns) and checks that pdns,
# pdns-recursor and DNSDist run, that the ports 5301 and 53 are served, and the
# DNS views (job "PowerDNS recursor test" of
# .github/workflows/tests-pdns-recursor.yml): a source in the LAN gets the VPN
# name and recursion, a source outside gets the public names of the
# authoritative server only, REFUSED for the VPN names and no recursion. The
# views are asked over UDP, TCP and DNS over HTTPS. There is no Apache in this
# mode, so the role runs with dns_over_https_before_certificate and DNSDist
# answers DoH itself on port 443 with its temporary certificate; the check
# also shows that DNSDist keeps that listener when Apache is not there. The
# sources are addresses added to the loopback of the test container and used
# with dig -b (curl --interface for DoH). Pebble is not started in this mode.
set -Eeuo pipefail

mode="${1:-full}"
case "${mode}" in
full | acme | recursor) ;;
*)
	echo "usage: $0 [full|acme|recursor]" >&2
	exit 2
	;;
esac

image=ansible-mailserver:ci
name=testhost
# The limit of the wait for the configuration; the acme mode is short
wait_minutes=60
case "${mode}" in
acme) wait_minutes=35 ;;
recursor) wait_minutes=18 ;;
esac
# The tags of the acme mode: what ssl.yml needs (packages, MariaDB for
# PowerDNS, the DNS service, lego)
acme_tags=os,mariadb,dns,ssl
# The tags of the recursor mode: the same without lego
recursor_tags=os,mariadb,dns
vars_file=tests/extra_vars.yml
host="$(sed -n 's/^mailserver_hostname: *//p' "${vars_file}")"
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
host="${host}.${domain}"
# The custom domains of the variable file, for the zones of the resolver of
# Boulder
custom_domains="$(awk '/^custom_domains:/ {f = 1; next} f && /^  - / {print $2; next} {f = 0}' "${vars_file}")"
# The VPN name of the DNS views, in the zone vpn.<domain> of the authoritative
# server, and the two sources: one in the private ranges (internal for DNSDist)
# and one outside them
vpn_zone="vpn.${domain}"
vpn_host="dns-views.vpn.${domain}"
vpn_ip=10.99.0.1
lan_source=10.99.0.7
outside_source=198.51.100.7

pebble_image=ghcr.io/letsencrypt/pebble:latest
acme_net=ci-acme
acme_subnet=172.30.0.0/24
pebble_ip=172.30.0.2
host_ip=172.30.0.10
pebble_ca=/etc/pebble.minica.pem
# Boulder (the acme mode) takes the address of Pebble; the two never run
# together. The resolver of its validators (tests/boulder-resolver) has the
# address that is also in .github/actions/boulder/action.yml.
boulder_ip=172.30.0.2
resolver_ip=172.30.0.3
boulder_ca=/etc/boulder.minica.pem
# The certificate of the TLS port of Boulder is made for the name boulder
if [ "${mode}" = acme ]; then
	ca_target="${boulder_ca}"
	extra_vars="{\"acme_directory\": \"https://boulder:4431/directory\", \"lego_ca_certificates\": \"${boulder_ca}\", \"lego_ca_server_name\": \"boulder\"}"
else
	ca_target="${pebble_ca}"
	extra_vars="{\"acme_directory\": \"https://pebble:14000/dir\", \"lego_ca_certificates\": \"${pebble_ca}\", \"lego_ca_server_name\": \"pebble\"}"
fi
# Without Apache (the recursor mode) DNSDist answers DoH itself on port 443
if [ "${mode}" = recursor ]; then
	extra_vars="${extra_vars%\}}, \"dns_over_https_before_certificate\": true}"
fi
ca_file="$(mktemp)"
failed=0

# The services that have to run after the configuration
services=(mariadb postfix dovecot httpd fail2ban opendkim opendmarc)

check_failed() {
	echo "##### $1: FAILED $2"
	failed=1
}

# One answer from DNSDist at the address of the container, from a source
# address: the header comments (status and flags) and the answer section. The
# transport is udp, tcp or doh (a POST of the message to DNSDist on port 443,
# which in the recursor mode answers DoH itself; curl -k, the certificate is
# the temporary one of the role). The error of a failed request stays in the
# output, and the checks fail on the missing answer.
ask() {
	local transport="$1" source="$2" qname="$3" qtype="$4"
	case "${transport}" in
	doh)
		docker exec "${name}" bash -c \
			"python3 /usr/local/bin/doh-query build '${qname}' '${qtype}' | curl -skS --http2 --max-time 10 --interface '${source}' -H 'content-type: application/dns-message' --data-binary @- 'https://${host_ip}/dns-query' | python3 /usr/local/bin/doh-query show; true" 2>&1
		;;
	tcp)
		docker exec "${name}" dig +tcp -b "${source}" "@${host_ip}" +time=5 \
			+tries=2 +noall +comments +answer "${qname}" "${qtype}" 2>&1
		;;
	*)
		docker exec "${name}" dig -b "${source}" "@${host_ip}" +time=5 \
			+tries=2 +noall +comments +answer "${qname}" "${qtype}" 2>&1
		;;
	esac
	# A dig without an answer is a failed check, not a failed script
	return 0
}

# The checks of the views: the label, the output of ask and a regular
# expression that has to be in it (view_has) or not (view_lacks). A failed
# check names itself, so that the summary of the JSON log shows it.
view_has() {
	if grep -Eq -- "$3" <<<"$2"; then
		echo "##### dns-views: ok $1"
	else
		check_failed "dns-views" "$1: expected $3, got: $(tr '\n' ' ' <<<"$2" | cut -c1-300)"
	fi
}

view_lacks() {
	if grep -Eq -- "$3" <<<"$2"; then
		check_failed "dns-views" "$1: unexpected $3"
	else
		echo "##### dns-views: ok $1"
	fi
}

# The views over one transport: a LAN source gets the VPN name from the
# recursor (the ra flag); an outside source gets the public zone from the
# authoritative server (the aa flag, no ra), is refused the VPN name and gets
# no recursion for another domain
check_views() {
	local transport="$1" out
	out="$(ask "${transport}" "${lan_source}" "${vpn_host}" A)"
	view_has "${transport}: the LAN gets the VPN name" "${out}" "${vpn_ip}"
	view_has "${transport}: the LAN is answered by the recursor" "${out}" \
		'flags:[a-z ]* ra[ ;]'
	out="$(ask "${transport}" "${outside_source}" "${domain}" SOA)"
	view_has "${transport}: outside gets the public zone" "${out}" 'status: NOERROR'
	view_has "${transport}: outside gets an authoritative answer" "${out}" \
		'flags:[a-z ]* aa[ ;]'
	view_lacks "${transport}: outside gets no recursion flag" "${out}" \
		'flags:[a-z ]* ra[ ;]'
	out="$(ask "${transport}" "${outside_source}" "${vpn_host}" A)"
	view_has "${transport}: outside is refused the VPN name" "${out}" \
		'status: REFUSED'
	out="$(ask "${transport}" "${outside_source}" example.com A)"
	view_has "${transport}: outside gets no recursion" "${out}" 'status: REFUSED'
}

# The recursor mode: the three DNS services run, the recursor listens on port
# 5301 and DNSDist on port 53 and, without Apache, on port 443 (DoH); then the
# views over UDP, TCP and DoH
check_recursor() {
	local port transport
	if docker exec "${name}" systemctl is-active --quiet pdns pdns-recursor dnsdist; then
		echo '##### dns services: ok'
	else
		check_failed dns-services 'pdns, pdns-recursor or dnsdist is not active'
	fi
	for port in 5300 5301 53; do
		if docker exec "${name}" bash -c \
			"ss -lunH 'sport = :${port}' | grep -q ."; then
			echo "##### port ${port}/udp: ok"
		else
			check_failed "port-${port}-udp" "nothing listens on ${port}/udp"
		fi
	done
	if docker exec "${name}" bash -c "ss -ltnH 'sport = :443' | grep -q ."; then
		echo '##### port 443/tcp (DoH of DNSDist): ok'
	else
		check_failed port-443-tcp 'DNSDist does not answer DoH on port 443'
	fi
	docker cp tests/doh_query.py "${name}:/usr/local/bin/doh-query"
	docker exec "${name}" bash -c \
		"pdnsutil list-zone '${vpn_zone}' >/dev/null 2>&1 || pdnsutil create-zone '${vpn_zone}' 'ns.${domain}.'"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" "${vpn_host}." \
		A 3600 "${vpn_ip}"
	docker exec "${name}" ip addr add "${lan_source}/32" dev lo || true
	docker exec "${name}" ip addr add "${outside_source}/32" dev lo || true
	for transport in udp tcp doh; do
		echo "##### dns-views: --- ${transport} ---"
		check_views "${transport}"
	done
}

# The network between Pebble and the test container, for the log: why can
# Pebble not reach DNSDist at host_ip:53 ("no route to host"), while lego in
# the test container does. Every command only prints; none of them can fail
# the script. A new container on the same network asks DNSDist over UDP and
# TCP, so that a rule that only blocks the address of Pebble can be told from
# one that blocks everything.
diagnose_network() {
	echo 'network: containers and addresses'
	docker network inspect "${acme_net}" \
		-f '{{range .Containers}}{{.Name}}={{.IPv4Address}} {{end}}' 2>&1
	echo 'network: bridge and neighbours of the runner'
	ip -br addr 2>&1 | grep -E 'br-|docker'
	ip neigh show 2>&1 | grep -E '172\.30\.0\.'
	echo 'network: firewall rules of the runner (FORWARD, DOCKER-USER)'
	sudo -n iptables -S FORWARD 2>&1 | head -n 20
	sudo -n iptables -S DOCKER-USER 2>&1 | head -n 10
	echo 'testhost: addresses, routes and neighbours'
	docker exec "${name}" ip -4 addr show 2>&1
	docker exec "${name}" ip -4 route 2>&1
	docker exec "${name}" ip neigh show 2>&1
	echo 'testhost: network units (active or not)'
	docker exec "${name}" systemctl is-active firewalld iptables nftables \
		NetworkManager systemd-resolved systemd-networkd 2>&1
	echo 'testhost: firewall rules inside the container'
	docker exec "${name}" bash -c \
		'nft list ruleset 2>&1 | head -n 40; iptables -S 2>&1 | head -n 30'
	echo 'testhost: sockets of port 53'
	docker exec "${name}" bash -c \
		'ss -lunp | grep ":53 "; ss -ltnp | grep ":53 "' 2>&1
	echo 'testhost: resolv.conf'
	docker exec "${name}" cat /etc/resolv.conf 2>&1
	echo 'testhost: journal of NetworkManager and systemd-resolved (last 15 lines)'
	docker exec "${name}" journalctl -u NetworkManager -u systemd-resolved \
		--no-pager -n 15 2>&1
	echo 'testhost: journal of dnsdist, pdns-recursor and pdns (last 30 lines)'
	docker exec "${name}" journalctl -u dnsdist -u pdns-recursor -u pdns \
		--no-pager -n 30 2>&1
	echo 'testhost: TXT of the challenge names from pdns, the recursor and DNSDist'
	local challenge endpoint
	for challenge in "_acme-challenge.${domain}" "_acme-challenge.vpn.${domain}" \
		"_acme-challenge.dyndns.${domain}"; do
		for endpoint in 127.0.0.1:5300 127.0.0.1:5301 "${host_ip}:53"; do
			echo "${challenge} at ${endpoint}"
			docker exec "${name}" dig "@${endpoint%:*}" -p "${endpoint##*:}" \
				+time=3 +tries=1 +noall +comments +answer TXT "${challenge}" 2>&1 |
				grep -E 'status:|TXT|timed out'
		done
	done
	echo 'probe: a new container on the network of Pebble asks DNSDist (UDP, TCP)'
	docker run --rm --network "${acme_net}" --entrypoint bash "${image}" -c \
		"dig @${host_ip} +time=3 +tries=1 +noall +comments SOA ${domain} 2>&1 | grep -E 'status:|timed out|unreachable'; dig @${host_ip} +tcp +time=3 +tries=1 +noall +comments SOA ${domain} 2>&1 | grep -E 'status:|timed out|unreachable|refused'; ip neigh show" 2>&1
	echo 'pebble: state'
	docker inspect pebble -f '{{.State.Status}} exit={{.State.ExitCode}}' 2>&1
}

# What the test container looks like when something failed
diagnose() (
	trap - ERR
	set +e
	{
		echo 'testhost: mailserver-converge (last 60 lines)'
		docker exec "${name}" journalctl -u mailserver-converge --no-pager -n 60 -o cat 2>&1
		echo 'testhost: failed units'
		docker exec "${name}" systemctl --failed --no-pager 2>&1
		echo 'testhost: fail2ban (journal, last 30 lines)'
		docker exec "${name}" journalctl -u fail2ban --no-pager -n 30 -o cat 2>&1
		echo 'testhost: fail2ban configuration test'
		docker exec "${name}" fail2ban-client -t 2>&1 | tail -n 20
		echo 'testhost: fail2ban log (last 40 lines)'
		docker exec "${name}" tail -n 40 /var/log/fail2ban.log 2>&1
		echo 'testhost: log files that the stock jails read'
		docker exec "${name}" ls -ld /var/log/maillog /var/log/secure \
			/var/log/audit/audit.log /var/log/mariadb/mariadb.log \
			/var/log/httpd /var/log/horde 2>&1
		echo 'testhost: log files of the jails'
		docker exec "${name}" ls -l /var/log/vsftpd.log \
			/var/log/php-fpm/www-error.log 2>&1
		echo 'testhost: wg-quick@wg0 (journal, last 30 lines)'
		docker exec "${name}" journalctl -u wg-quick@wg0 --no-pager -n 30 -o cat 2>&1
		echo 'testhost: sockets'
		docker exec "${name}" ss -ltn 2>&1
		echo 'pebble: log (last 40 lines)'
		docker logs --tail 40 pebble 2>&1
		echo 'boulder: log (last 60 lines) and the resolver of its validators'
		docker logs --tail 60 boulder-run 2>&1 | cut -c 1-300
		docker logs --tail 30 boulder-resolver 2>&1 | cut -c 1-300
		echo 'testhost: CA file and name of pebble'
		docker exec "${name}" ls -l "${pebble_ca}" 2>&1
		docker exec "${name}" getent hosts pebble 2>&1
		diagnose_network
	} 2>&1 | cut -c1-480 | sed 's/^/##### diagnose: /'
)
trap diagnose ERR

docker network create --subnet "${acme_subnet}" "${acme_net}"
# The recursor mode needs no ACME server; its CA file stays empty. The acme
# mode uses Boulder, which the job started before this script
# (.github/actions/boulder, the container boulder-run); the full mode still
# uses Pebble.
case "${mode}" in
acme)
	if ! docker inspect boulder-run >/dev/null 2>&1; then
		echo '##### acme: boulder-run does not exist; containers on the runner:' >&2
		docker ps -a --format '##### acme: {{.Names}} {{.Image}} {{.Status}}' >&2
		exit 1
	fi
	docker network connect --ip "${boulder_ip}" --alias boulder \
		"${acme_net}" boulder-run
	# The resolver of the validators (tests/boulder-resolver; the image and the
	# certificate come from .github/actions/boulder): Unbound on this network.
	# DNSDist sees it as a public source, so it reaches the authoritative
	# server only, as the resolver of Let's Encrypt does. The test container
	# does not have to be up: Unbound asks it only when a validator asks.
	docker run -d --name boulder-resolver --network "${acme_net}" \
		--ip "${resolver_ip}" \
		-e "RESOLVER_IP=${resolver_ip}" -e "UPSTREAM_IP=${host_ip}" \
		-e "ZONES=${domain} ${custom_domains}" \
		-v "${RUNNER_TEMP:?}/resolver:/conf:ro" \
		boulder-resolver:ci
	curl -ks --retry 30 --retry-all-errors --retry-delay 1 -o /dev/null \
		"https://${resolver_ip}/dns-query"
	curl -ksf --retry 30 --retry-all-errors --retry-delay 2 -o /dev/null \
		"https://${boulder_ip}:4431/directory"
	cp "${RUNNER_TEMP}/boulder/test/certs/ipki/minica.pem" "${ca_file}"
	;;
full)
	docker run -d --name pebble --network "${acme_net}" --ip "${pebble_ip}" \
		-e PEBBLE_VA_NOSLEEP=1 "${pebble_image}" \
		-config /test/config/pebble-config.json -dnsserver "${host_ip}:53"
	curl -ksf --retry 30 --retry-all-errors --retry-delay 2 -o /dev/null \
		"https://${pebble_ip}:14000/dir"
	docker cp pebble:/test/certs/pebble.minica.pem "${ca_file}"
	;;
esac
chmod 0644 "${ca_file}"

mkdir -p config
cp "${vars_file}" config/extra_vars.yml

# The container is created, gets the CA file and then starts, so the file is
# there when lego runs
tag_args=()
case "${mode}" in
acme) tag_args=(-e "MAILSERVER_TAGS=${acme_tags}") ;;
recursor) tag_args=(-e "MAILSERVER_TAGS=${recursor_tags}") ;;
esac
# The container uses the kernel of the runner, and wg-quick@wg0 of the role
# needs the WireGuard module there. Ubuntu's AppArmor profile of wg-quick also
# confines wg-quick in the container; the servers run AlmaLinux and have no
# such profile (the VPN routing test does the same, .github/workflows/tests.yml).
# The runner is discarded after the job.
for module in wireguard nf_tables nft_nat nft_masq iptable_nat ip6table_nat; do
	sudo modprobe "${module}" 2>/dev/null || true
done
if [ -e /etc/apparmor.d/wg-quick ]; then
	sudo apparmor_parser -R /etc/apparmor.d/wg-quick 2>/dev/null || true
fi
docker create --name "${name}" --hostname "${host}" --privileged \
	--network "${acme_net}" --ip "${host_ip}" \
	--add-host "pebble:${pebble_ip}" --add-host "boulder:${boulder_ip}" \
	--cgroupns=host --shm-size=2g --stop-signal=SIGRTMIN+3 \
	--tmpfs /run --tmpfs /run/lock --tmpfs /tmp \
	-v /sys/fs/cgroup:/sys/fs/cgroup:rw \
	-v "${PWD}/config:/config:ro" \
	-v ci-state:/var/lib/mailserver-state \
	-e "MAILSERVER_EXTRA_VARS=${extra_vars}" \
	${tag_args[@]+"${tag_args[@]}"} \
	"${image}"
docker cp "${ca_file}" "${name}:${ca_target}"
# The self-signed certificate of the DoH of DNSDist, which the validators of
# Boulder trust (.github/actions/boulder); the paths are in
# tests/extra_vars.yml. The role leaves existing files alone. Without them (the
# other modes) the role makes its own.
if [ "${mode}" = acme ]; then
	docker cp "${RUNNER_TEMP:?}/doh-early/cert.pem" \
		"${name}:/etc/dnsdist-doh-temporary.pem"
	docker cp "${RUNNER_TEMP}/doh-early/key.pem" \
		"${name}:/etc/dnsdist-doh-temporary.key"
fi
docker start "${name}"
echo "##### deploy: started, waiting up to ${wait_minutes} minutes"

# mailserver-converge.service is a oneshot unit: activating while the role
# runs, active when it succeeded, failed when it did not
deadline=$((SECONDS + wait_minutes * 60))
state=unknown
started="${SECONDS}"
while [ "${SECONDS}" -lt "${deadline}" ]; do
	state="$(docker exec "${name}" systemctl is-active mailserver-converge \
		2>/dev/null || true)"
	task="$(docker exec "${name}" journalctl -u mailserver-converge --no-pager \
		-n 400 -o cat 2>/dev/null | grep -E '^(TASK|RUNNING HANDLER)' |
		tail -n 1 | cut -c1-200 || true)"
	echo "##### progress: $((SECONDS - started)) s, ${state}, task: ${task:-none yet}"
	case "${state}" in
	active | failed) break ;;
	esac
	sleep 30
done
if [ "${state}" != active ]; then
	check_failed deploy "mailserver-converge is ${state}"
	diagnose
	exit 1
fi
echo '##### deploy: the role ran through'

# The recursor mode stops here: the DNS part of the role ran, and its three
# services and the views are checked
if [ "${mode}" = recursor ]; then
	check_recursor
	if [ "${failed}" -ne 0 ]; then
		diagnose
		exit 1
	fi
	echo '##### recursor test: ok'
	exit 0
fi

# The acme mode stops here: the part of the role that was run issued the
# certificate, and Pebble is the issuer
if [ "${mode}" = acme ]; then
	# Boulder keeps the Common Name, as Let's Encrypt does (Pebble drops it):
	# the subject is the domain, and the certificate is not self-signed
	subject="$(docker exec "${name}" bash -c \
		'openssl x509 -noout -subject -nameopt RFC2253 -in /etc/letsencrypt/live/*/fullchain.pem')"
	issuer="$(docker exec "${name}" bash -c \
		'openssl x509 -noout -issuer -nameopt RFC2253 -in /etc/letsencrypt/live/*/fullchain.pem')"
	echo "##### certificate: ${subject}"
	echo "##### certificate: ${issuer}"
	if [ "${subject}" != "subject=CN=${domain}" ] ||
		[ "${subject#subject=}" = "${issuer#issuer=}" ]; then
		check_failed certificate "subject or issuer is wrong: ${subject}; ${issuer}"
		diagnose
		exit 1
	fi
	echo 'Boulder issued the certificate'
	exit 0
fi

# The services are enabled and running
for unit in "${services[@]}"; do
	if docker exec "${name}" systemctl is-active --quiet "${unit}"; then
		echo "##### service ${unit}: ok"
	else
		check_failed "service-${unit}" "${unit} is not active"
	fi
done

# The mail ports answer
# A service that was restarted at the end of the play may need a moment, so
# every port gets up to 30 seconds
for port in 25 587 993; do
	if docker exec "${name}" bash -c \
		"for i in \$(seq 15); do (exec 3<>/dev/tcp/127.0.0.1/${port}) 2>/dev/null && exit 0; sleep 2; done; exit 1"; then
		echo "##### port ${port}: ok"
	else
		check_failed "port-${port}" "nothing listens on ${port}"
	fi
done

# The other ports of docs/container.md listen (on any address)
for port in 465 143 110 995 80 443 21 53; do
	if docker exec "${name}" bash -c \
		"for i in \$(seq 15); do ss -ltnH 'sport = :${port}' | grep -q . && exit 0; sleep 2; done; exit 1"; then
		echo "##### port ${port}: ok"
	else
		check_failed "port-${port}" "nothing listens on ${port}"
	fi
done
port=53
if docker exec "${name}" bash -c \
	"for i in \$(seq 15); do ss -lunH 'sport = :${port}' | grep -q . && exit 0; sleep 2; done; exit 1"; then
	echo "##### port ${port}/udp: ok"
else
	check_failed "port-${port}-udp" "nothing listens on ${port}/udp"
fi

# The UDP port of WireGuard belongs to the kernel and is not in the list of
# ss, so ask wg for the port of the interface
if docker exec "${name}" bash -c \
	"for i in \$(seq 15); do [ \"\$(wg show wg0 listen-port 2>/dev/null)\" = 25472 ] && exit 0; sleep 2; done; exit 1"; then
	echo '##### port 25472/udp: ok'
else
	check_failed port-25472-udp 'wg0 does not listen on 25472/udp'
fi

# The volumes of docs/container.md: the state is on a volume and holds the
# generated passwords; /config is not mounted any more after the run
if docker inspect "${name}" \
	-f '{{range .Mounts}}{{.Destination}}={{.Type}} {{end}}' |
	grep -q '/var/lib/mailserver-state=volume'; then
	echo '##### volume mailserver-state: ok'
else
	check_failed volume-state 'no volume at /var/lib/mailserver-state'
fi
if docker exec "${name}" test -s /var/lib/mailserver-state/secrets.yml; then
	echo '##### secrets.yml: ok'
else
	check_failed secrets 'secrets.yml is missing or empty on the volume'
fi
if docker exec "${name}" bash -c '! grep -q " /config " /proc/mounts'; then
	echo '##### config unmounted: ok'
else
	check_failed config-unmounted '/config is still mounted after the run'
fi

# The certificate of Pebble is installed for the host name
if docker exec "${name}" bash -c \
	"ls /etc/letsencrypt/live/*/fullchain.pem >/dev/null 2>&1"; then
	echo '##### certificate: ok'
else
	check_failed certificate 'no certificate in /etc/letsencrypt/live'
fi

if [ "${failed}" -ne 0 ]; then
	diagnose
	exit 1
fi
echo '##### full build: ok'
