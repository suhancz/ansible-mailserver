#!/bin/bash
# Full build of the 2.x role in a container: deploys the role in the image of
# the Dockerfile with Boulder as the ACME server, and checks the services, the
# ports and DNS over HTTPS after the configuration. Never run this on a real
# server. Run it from the root of the repository, with Docker, after building
# the image and starting Boulder (.github/actions/boulder, which the jobs of
# .github/workflows/full-build.yml use):
#   docker build -t ansible-mailserver:ci . && bash tests/container_deploy.sh
#
# The certificates come from Boulder, the CA software of Let's Encrypt, in a
# second container on a Docker network with fixed addresses: the test domains
# cannot pass the validation of a real ACME server. The validators of Boulder
# read the dns-01 challenge from the DNS service of the test container through
# a resolver of their own (tests/boulder-resolver), a public source for
# DNSDist like the resolver of Let's Encrypt, and lego trusts the CA of Boulder
# (lego_ca_certificates). The CA file is copied into the container before it
# starts. The test names look like real ones (tests/extra_vars.yml): Boulder
# refuses names under a TLD that is not public.
#
# In the full mode Apache serves DNS over HTTPS after the certificate, and the
# script checks that Apache, not DNSDist, owns port 443 then, and that the
# views (LAN source: VPN names and recursion; outside source: public names of
# the authoritative server only) are the same over DoH on every name of the
# role as over plain DNS. Then it checks dyndns-sync (tests/dyndns_sync_check.sh,
# run in the container): the result of its first run, the two Apache includes
# and the address list, and a record that is added to a dyndns zone and has to
# reach them after a second run.
#
# Lines that start with "##### " are events of the log (tests/ci_log_to_json.py).
# A line "##### name: FAILED ..." is a failed check; it is also in the summary
# at the top of the JSON file of the log.
#
# With the argument acme the script runs only the part of the role that issues
# the certificates (the tags os, mariadb, dns and ssl, MAILSERVER_TAGS of
# docker/mailserver-converge.sh) and checks that Boulder issued the certificate
# (job "ACME test" of .github/workflows/full-build.yml). It is much shorter
# than the full build, so a failure of the ACME part shows early and alone.
#
# With the argument recursor the script runs only the part of the role that sets
# up the DNS service (the tags os, mariadb and dns) and checks that pdns,
# pdns-recursor and DNSDist run, that the ports 5301 and 53 are served, and the
# DNS views (job "PowerDNS recursor test" of
# .github/workflows/full-build.yml): a source in the LAN gets the VPN
# name and recursion, a source outside gets the public names of the
# authoritative server only, REFUSED for the VPN names and no recursion. The
# views are asked over UDP and TCP; DoH is tested in the full mode, behind
# Apache. There is no Apache in this mode, and the task that hands port 443 to
# Apache is tagged dns, so it runs here and removes the early DoH listener of
# DNSDist: the check is that port 443 is free afterwards. The sources are
# addresses added to the loopback of the test container and used with dig -b.
# Boulder is not started in this mode.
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

acme_net=ci-acme
acme_subnet=172.30.0.0/24
host_ip=172.30.0.10
# Boulder (started by the job before this script, the container boulder-run)
# joins the network of the test with this address. The resolver of its
# validators (tests/boulder-resolver) has the address that is also in
# .github/actions/boulder/action.yml.
boulder_ip=172.30.0.2
resolver_ip=172.30.0.3
boulder_ca=/etc/boulder.minica.pem
# The certificate of the TLS port of Boulder is made for the name boulder
extra_vars="{\"acme_directory\": \"https://boulder:4431/directory\", \"lego_ca_certificates\": \"${boulder_ca}\", \"lego_ca_server_name\": \"boulder\"}"
# The DoH variables of tests/extra_vars.yml (early DoH of DNSDist until Apache
# is there) apply to every mode
ca_file="$(mktemp)"
failed=0

# The services that have to run after the configuration
services=(mariadb postfix dovecot httpd fail2ban opendkim opendmarc pdns pdns-recursor dnsdist)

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
# doh_url is the URL of the DoH service and doh_name its host name, when it is
# not the address of the container: curl --resolve points the name at the
# address, so that Apache picks the virtual host.
doh_url="https://${host_ip}/dns-query"
doh_name=''
ask() {
	local transport="$1" source="$2" qname="$3" qtype="$4" resolve=''
	case "${transport}" in
	doh)
		if [ -n "${doh_name}" ]; then
			resolve="--resolve ${doh_name}:443:${host_ip}"
		fi
		docker exec -i "${name}" bash -s -- "${source}" "${doh_url}" \
			"${qname}" "${qtype}" "${resolve}" 2>&1 <<-'EOF'
				# The first line of the output has the numbers of the request: the exit
				# code of curl, the HTTP status, the seconds to the TCP connection, to
				# the end of the TLS handshake and in all, the status line and the first
				# bytes of the body. A failed check shows them in its message.
				src="$1" url="$2" qname="$3" qtype="$4" resolve="$5"
				rm -f /tmp/doh-body /tmp/doh-hdr /tmp/doh-msg
				python3 /usr/local/bin/doh-query build "${qname}" "${qtype}" >/tmp/doh-msg
				# A request that got no HTTP answer at all (curl failed) is repeated
				# twice, 2 seconds apart; an answer with a wrong content is not
				# repeated. The number of attempts is in the first line.
				attempt=1
				while :; do
					w="$(curl -skS --http2 --max-time 10 --interface "${src}" ${resolve} \
							-H 'content-type: application/dns-message' --data-binary @/tmp/doh-msg \
							-o /tmp/doh-body -D /tmp/doh-hdr \
							-w 'http=%{http_code} ct=%{time_connect} tls=%{time_appconnect} total=%{time_total}' \
							"${url}" 2>/tmp/doh-err)"
					rc=$?
					if [ "${rc}" -eq 0 ] || [ "${attempt}" -ge 3 ]; then
						break
					fi
					attempt=$((attempt + 1))
					sleep 2
				done
				echo "doh-request: rc=${rc} attempts=${attempt} ${w} $(head -n 1 /tmp/doh-hdr 2>/dev/null | tr -d '\r') body=$(head -c 12 /tmp/doh-body 2>/dev/null | tr -c '[:print:]' '.')"
				cat /tmp/doh-err
				cat /tmp/doh-body 2>/dev/null | python3 /usr/local/bin/doh-query show 2>&1
				true
			EOF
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
	# The task that hands port 443 to Apache (tasks/dnsdist_doh_switch.yml) is
	# tagged dns, so it runs in this mode too and takes the early DoH listener
	# of DNSDist away; there is no Apache here, so nothing may hold the port.
	# DoH is tested in the full mode, behind Apache.
	if docker exec "${name}" bash -c "ss -ltnH 'sport = :443' | grep -q ."; then
		check_failed port-443-free 'something listens on port 443 after the handoff'
	else
		echo '##### port 443/tcp is free after the handoff: ok'
	fi
	docker exec "${name}" bash -c \
		"pdnsutil list-zone '${vpn_zone}' >/dev/null 2>&1 || pdnsutil create-zone '${vpn_zone}' 'ns.${domain}.'"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" "${vpn_host}." \
		A 3600 "${vpn_ip}"
	docker exec "${name}" ip addr add "${lan_source}/32" dev lo || true
	docker exec "${name}" ip addr add "${outside_source}/32" dev lo || true
	check_port_443_sources
	for transport in udp tcp; do
		echo "##### dns-views: --- ${transport} ---"
		check_views "${transport}"
	done
}

# TCP to port 443 from the default source, the LAN source and the outside
# source, in the recursor mode: there is no Apache, and port 443 is free after
# the handoff, so a listener of Python on all addresses answers. What the probe
# tests is the path to port 443 in the deployed server (firewalld, nftables,
# kernel), the same that the DoH checks of the full mode use, in about 11
# minutes and not 25. A source that does not connect fails the check; the
# diagnostics of diagnose then show the firewall.
check_port_443_sources() {
	local source out
	local args
	docker exec -d "${name}" bash -c \
		'cd /tmp && exec python3 -m http.server 443 >/dev/null 2>&1'
	sleep 2
	for source in default "${lan_source}" "${outside_source}"; do
		args=''
		if [ "${source}" != default ]; then
			args="--interface ${source}"
		fi
		out="$(docker exec "${name}" bash -c \
			"curl -sS -o /dev/null --connect-timeout 5 --max-time 8 -w 'http=%{http_code} ct=%{time_connect}' ${args} 'http://${host_ip}:443/' 2>&1")" || true
		if grep -q 'http=200' <<<"${out}"; then
			echo "##### port-443-source: ok ${source}: ${out}"
		else
			check_failed "port-443-source" "${source} did not connect to ${host_ip}:443: ${out}"
		fi
	done
	docker exec "${name}" pkill -f 'http.server 443' || true
}

# The network between Boulder and the test container, for the log: why can
# the resolver of the validators not reach DNSDist at host_ip:53, while lego in
# the test container does. Every command only prints; none of them can fail
# the script. A new container on the same network asks DNSDist over UDP and
# TCP, so that a rule that only blocks one address can be told from one that
# blocks everything.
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
	echo 'probe: a new container on the network of the test asks DNSDist (UDP, TCP)'
	docker run --rm --network "${acme_net}" --entrypoint bash "${image}" -c \
		"dig @${host_ip} +time=3 +tries=1 +noall +comments SOA ${domain} 2>&1 | grep -E 'status:|timed out|unreachable'; dig @${host_ip} +tcp +time=3 +tries=1 +noall +comments SOA ${domain} 2>&1 | grep -E 'status:|timed out|unreachable|refused'; ip neigh show" 2>&1
	echo 'boulder: state'
	docker inspect boulder-run -f '{{.State.Status}} exit={{.State.ExitCode}}' 2>&1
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
		echo 'boulder: log (last 60 lines) and the resolver of its validators'
		docker logs --tail 60 boulder-run 2>&1 | cut -c 1-300
		docker logs --tail 30 boulder-resolver 2>&1 | cut -c 1-300
		echo 'testhost: CA file and name of boulder'
		docker exec "${name}" ls -l "${boulder_ca}" 2>&1
		docker exec "${name}" getent hosts boulder 2>&1
		echo 'testhost: port 443 (who listens) and the DoH of DNSDist'
		docker exec "${name}" ss -ltnp 'sport = :443' 2>&1
		docker exec "${name}" ss -ltnp 'sport = :8053' 2>&1
		docker exec "${name}" bash -c \
			'ls /etc/httpd/conf.d /etc/httpd/snippets | grep -i doh; grep -v "^ *--" /etc/dnsdist/dnsdist.conf | grep -i -e doh -e 443' 2>&1
		echo 'testhost: Apache DoH snippet and the modules of the proxy'
		docker exec "${name}" bash -c \
			'grep -v "^#" /etc/httpd/snippets/dns-over-https.inc; httpd -M 2>&1 | grep -E "proxy|http2|rewrite|headers|ssl"' 2>&1
		echo 'testhost: debug logging of Apache for http2 and proxy, on for the requests below'
		docker exec "${name}" bash -c \
			"echo 'LogLevel warn http2:trace2 proxy_http2:trace2 proxy:trace2' > /etc/httpd/conf.d/zz-debug-log.conf; : > /var/log/httpd/error_log; systemctl reload httpd; sleep 2; systemctl is-active httpd" 2>&1
		echo 'testhost: one DoH request from the default source, curl -v (last 25 lines)'
		docker exec "${name}" bash -c \
			"rm -f /tmp/doh-body; python3 /usr/local/bin/doh-query build ${domain} SOA >/tmp/doh-msg; curl -skv --http2 --connect-timeout 5 --max-time 10 --resolve ${domain}:443:${host_ip} -H 'content-type: application/dns-message' --data-binary @/tmp/doh-msg -o /tmp/doh-body https://${domain}/dns-query 2>&1 | tail -n 25; ls -l /tmp/doh-body; head -c 200 /tmp/doh-body | od -c | head -n 6" 2>&1
		echo 'testhost: the same from the source of the views test (curl -v, last 25 lines)'
		docker exec "${name}" bash -c \
			"rm -f /tmp/doh-body; curl -skv --http2 --connect-timeout 5 --max-time 10 --interface ${lan_source} --resolve ${domain}:443:${host_ip} -H 'content-type: application/dns-message' --data-binary @/tmp/doh-msg -o /tmp/doh-body https://${domain}/dns-query 2>&1 | tail -n 25; ls -l /tmp/doh-body" 2>&1
		echo 'testhost: the same with the query piped, a body without a length (curl -v, last 25 lines)'
		docker exec "${name}" bash -c \
			"rm -f /tmp/doh-body; python3 /usr/local/bin/doh-query build ${domain} SOA | curl -skv --http2 --connect-timeout 5 --max-time 10 --resolve ${domain}:443:${host_ip} -H 'content-type: application/dns-message' --data-binary @- -o /tmp/doh-body https://${domain}/dns-query 2>&1 | tail -n 25; ls -l /tmp/doh-body" 2>&1
		echo 'testhost: error log of Apache for http2 and proxy (last 60 lines), then debug logging off'
		docker exec "${name}" bash -c \
			"grep -E 'http2|proxy|h2_|AH0' /var/log/httpd/error_log | grep -v stapling | cut -c1-300 | tail -n 60; rm -f /etc/httpd/conf.d/zz-debug-log.conf; systemctl reload httpd" 2>&1
		echo "testhost: fail2ban banned: $(docker exec "${name}" fail2ban-client banned 2>&1 | tr '\n' ' ' | cut -c 1-430)"
		echo "testhost: listen queue of port 443: $(docker exec "${name}" ss -ltn 'sport = :443' 2>&1 | tr '\n' ' ' | cut -c 1-180)"
		echo 'testhost: plain TCP to port 443 and to port 53 from that source (bash /dev/tcp)'
		docker exec "${name}" bash -c \
			"for p in 443 53; do timeout 5 curl -s -o /dev/null --interface ${lan_source} --connect-timeout 4 telnet://${host_ip}:\${p} && echo \"port \${p}: connect ok\" || echo \"port \${p}: connect failed (\$?)\"; done; ip -o addr show lo; ip route get ${host_ip} from ${lan_source} 2>&1" 2>&1
		echo 'testhost: what could drop port 443 from the source of the views test (firewalld, nftables, iptables, kernel)'
		docker exec -i "${name}" bash -s -- "${lan_source}" "${host_ip}" 2>&1 <<-'EOF'
			src="$1" dst="$2"
			echo "services: $(systemctl is-active firewalld nftables iptables ip6tables 2>&1 | tr '\n' ' ')"
			echo "firewalld default zone: $(firewall-cmd --get-default-zone 2>&1), active: $(firewall-cmd --get-active-zones 2>&1 | tr '\n' ' ')"
			echo "firewalld rich rules: $(firewall-cmd --list-rich-rules 2>&1 | tr '\n' ' ' | cut -c1-300)"
			echo "firewalld log-denied: $(firewall-cmd --get-log-denied 2>&1), panic: $(firewall-cmd --query-panic 2>&1)"
			echo 'firewalld public zone:'
			firewall-cmd --zone=public --list-all 2>&1 | grep -E 'target|interfaces|sources|services|rich' | cut -c1-300
			echo "nft tables: $(nft list tables 2>&1 | tr '\n' ' ')"
			echo 'nft rules with the test sources, port 443, drop or reject (the hook and policy accept lines are left out):'
			nft -a list ruleset 2>&1 | grep -n -E '10\.99\.0\.|198\.51\.100\.|dport.*443|drop|reject' | head -n 25
			echo 'iptables (filter, raw, mangle) with the test sources, port 443, DROP, REJECT or a policy:'
			(iptables -S; iptables -t raw -S; iptables -t mangle -S) 2>&1 | grep -E '10\.99\.0\.|443|DROP|REJECT|^-P ' | head -n 15
			echo "kernel rp_filter all/lo, accept_local all/lo, route_localnet, ip_forward: $(sysctl -n net.ipv4.conf.all.rp_filter net.ipv4.conf.lo.rp_filter net.ipv4.conf.all.accept_local net.ipv4.conf.lo.accept_local net.ipv4.conf.all.route_localnet net.ipv4.ip_forward 2>&1 | tr '\n' ' ')"
			echo "ip rule: $(ip rule 2>&1 | tr '\n' ';')"
			echo "local routes of the test addresses: $(ip route show table local 2>&1 | grep -E "${src}|${dst}" | tr '\n' ';' | cut -c1-300)"
			nstat -n >/dev/null 2>&1
			timeout 3 curl -s -o /dev/null --interface "${src}" --connect-timeout 2 "telnet://${dst}:443"
			echo "TCP counters that changed after one connect to port 443 from the source: $(nstat -z 2>&1 | grep -E 'ListenDrops|ListenOverflows|TCPReqQFull|TCPSynRetrans|TCPTimeouts|IpInAddrErrors|IpInDiscards' | tr -s ' ' | tr '\n' ';' | cut -c1-400)"
			echo "fail2ban banned addresses: $(fail2ban-client banned 2>&1 | grep -oE "'[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+'" | sort -u | tr '\n' ' ')"
		EOF
		echo 'testhost: DoH of DNSDist directly on the loopback (h2c, with the forwarded header)'
		docker exec "${name}" bash -c \
			"python3 /usr/local/bin/doh-query build ${domain} SOA | curl -sS --http2-prior-knowledge --max-time 10 -H 'content-type: application/dns-message' -H 'X-Forwarded-For: ${lan_source}' --data-binary @- http://127.0.0.1:8053/dns-query | python3 /usr/local/bin/doh-query show" 2>&1
		echo 'testhost: DoH of DNSDist directly on the loopback, forwarded for the outside source'
		docker exec "${name}" bash -c \
			"python3 /usr/local/bin/doh-query build ${domain} SOA | curl -sS --http2-prior-knowledge --max-time 10 -H 'content-type: application/dns-message' -H 'X-Forwarded-For: ${outside_source}' --data-binary @- http://127.0.0.1:8053/dns-query | python3 /usr/local/bin/doh-query show" 2>&1
		echo 'testhost: error log of Apache (last 25 lines) and journal of DNSDist (last 15 lines)'
		docker exec "${name}" bash -c 'tail -n 25 /var/log/httpd/error_log' 2>&1
		docker exec "${name}" journalctl -u dnsdist --no-pager -n 15 2>&1
		diagnose_network
	} 2>&1 | cut -c1-480 | sed 's/^/##### diagnose: /'
)
trap diagnose ERR

docker network create --subnet "${acme_subnet}" "${acme_net}"
# The recursor mode needs no ACME server; its CA file stays empty. The other
# modes use Boulder, which the job started before this script
# (.github/actions/boulder, the container boulder-run).
case "${mode}" in
acme | full)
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
	--add-host "boulder:${boulder_ip}" \
	--cgroupns=host --shm-size=2g --stop-signal=SIGRTMIN+3 \
	--tmpfs /run --tmpfs /run/lock --tmpfs /tmp \
	-v /sys/fs/cgroup:/sys/fs/cgroup:rw \
	-v "${PWD}/config:/config:ro" \
	-v ci-state:/var/lib/mailserver-state \
	-e "MAILSERVER_EXTRA_VARS=${extra_vars}" \
	${tag_args[@]+"${tag_args[@]}"} \
	"${image}"
docker cp "${ca_file}" "${name}:${boulder_ca}"
# The self-signed certificate of the DoH of DNSDist, which the validators of
# Boulder trust (.github/actions/boulder); the paths are in
# tests/extra_vars.yml. The role leaves existing files alone. Without them (the
# recursor mode) the role makes its own.
if [ "${mode}" != recursor ]; then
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
# certificate, and Boulder is the issuer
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

# The certificate of Boulder is installed for the host name
if docker exec "${name}" bash -c \
	"ls /etc/letsencrypt/live/*/fullchain.pem >/dev/null 2>&1"; then
	echo '##### certificate: ok'
else
	check_failed certificate 'no certificate in /etc/letsencrypt/live'
fi

# Port 443 after the handoff: until the certificate existed DNSDist answered
# DoH there (dns_over_https_before_certificate); now Apache owns the port and
# DNSDist is behind it on the loopback port. Both on 443 would have stopped one
# of them from starting, so this is the check that the switch worked in a
# running server and not only in the files.
check_port_443() {
	local listeners
	listeners="$(docker exec "${name}" ss -ltnpH 'sport = :443' 2>&1 || true)"
	echo "##### port 443: ${listeners//$'\n'/ ; }"
	if grep -q httpd <<<"${listeners}" && ! grep -q dnsdist <<<"${listeners}"; then
		echo '##### port 443 is Apache, not DNSDist: ok'
	else
		check_failed port-443-owner 'port 443 does not belong to Apache alone'
	fi
	if docker exec "${name}" bash -c \
		"ss -ltnH 'sport = :8053' | grep -q 127.0.0.1"; then
		echo '##### DoH of DNSDist on 127.0.0.1:8053: ok'
	else
		check_failed port-8053 'DNSDist does not listen on 127.0.0.1:8053'
	fi
}

# DNS over HTTPS by Apache on every name of the role: the path on the host
# name, on the mail domain and on the custom domains (templates/httpd). The
# views are those of plain DNS: Apache
# passes the address of the peer (curl --interface) to DNSDist. The names pick
# the vhosts (curl --resolve); the certificate is not checked (curl -k).
check_doh_names() {
	local domain_name target
	docker cp tests/doh_query.py "${name}:/usr/local/bin/doh-query"
	docker exec "${name}" bash -c \
		"pdnsutil list-zone '${vpn_zone}' >/dev/null 2>&1 || pdnsutil create-zone '${vpn_zone}' 'ns.${domain}.'"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" "${vpn_host}." \
		A 3600 "${vpn_ip}"
	docker exec "${name}" ip addr add "${lan_source}/32" dev lo || true
	docker exec "${name}" ip addr add "${outside_source}/32" dev lo || true
	# Apache may need a moment after the last restart of the play: wait until it
	# answers DoH from the default source (60 seconds at most) and log how long
	# it took, so that a slow start shows in the log and is not hidden
	local start="${SECONDS}" ready=0
	while [ $((SECONDS - start)) -lt 60 ]; do
		if docker exec "${name}" bash -c \
			"python3 /usr/local/bin/doh-query build '${domain}' SOA | curl -sk --http2 --connect-timeout 3 --max-time 5 --resolve '${domain}:443:${host_ip}' -H 'content-type: application/dns-message' --data-binary @- -f -o /dev/null 'https://${domain}/dns-query'"; then
			ready=1
			break
		fi
		sleep 2
	done
	echo "##### doh: Apache answered after $((SECONDS - start)) s (ready=${ready})"
	for target in "${host}|/dns-query" \
		$(for domain_name in ${domain} ${custom_domains}; do
			echo "${domain_name}|/dns-query"
		done); do
		doh_name="${target%%|*}"
		doh_url="https://${doh_name}${target#*|}"
		echo "##### dns-views: --- doh ${doh_url} ---"
		check_views doh
	done
	doh_name=''
	doh_url="https://${host_ip}/dns-query"
}

# dyndns-sync (templates/dyndns/dyndns-sync.sh.j2). The task of the role that
# starts it has failed_when: false, so a green deploy says nothing about the
# script. Here the first run is read (the result of the service, the two Apache
# includes and the address list), and then a record is added to a dyndns zone
# and the service is started again: the record has to reach the include of
# every zone and the address list, and the include of the admin only when the
# zone is the admin's. The paths come from defaults/main.yml. The checks run
# inside the container; every line "ok ..." or "fail ..." of the script there
# becomes an event of the log here.
check_dyndns_sync() {
	local admin_inc all_inc list admin out line
	admin_inc="$(sed -n 's/^dyndns_forward_dns_file: *//p' defaults/main.yml | tr -d "\"'")"
	all_inc="$(sed -n 's/^dyndns_forward_dns_all_file: *//p' defaults/main.yml | tr -d "\"'")"
	list="$(sed -n 's/^dyndns_addresses_file: *//p' defaults/main.yml | tr -d "\"'")"
	admin="$(sed -n 's/^mailserver_admin_user: *//p' "${vars_file}")"
	docker cp tests/dyndns_sync_check.sh "${name}:/usr/local/bin/dyndns-sync-check"
	out="$(docker exec "${name}" bash /usr/local/bin/dyndns-sync-check \
		"${domain}" "${admin}" "${admin_inc}" "${all_inc}" "${list}" 2>&1 || true)"
	if ! grep -q '^ok ' <<<"${out}"; then
		check_failed dyndns-sync "no check ran: $(tr '\n' ' ' <<<"${out}" | cut -c1-300)"
		return 0
	fi
	while IFS= read -r line; do
		case "${line}" in
		'ok '*) echo "##### dyndns-sync: ok ${line#ok }" ;;
		'fail '*) check_failed dyndns-sync "${line#fail }" ;;
		*) echo "dyndns-sync: ${line}" ;;
		esac
	done <<<"${out}"
}

check_port_443
check_doh_names
check_dyndns_sync

if [ "${failed}" -ne 0 ]; then
	diagnose
	exit 1
fi
echo '##### full build: ok'
