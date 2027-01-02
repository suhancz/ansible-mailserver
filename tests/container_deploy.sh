#!/bin/bash
# Deploys the role in a container built from the Dockerfile, removes the
# container and starts a new one on the same volumes, and checks the services
# and the data after both starts (job "Deployment in a container" of
# .github/workflows/tests.yml). Never run this on a real server. Run it from the
# root of the repository, with Docker, after building the image:
#   docker build -t ansible-mailserver:ci . && bash tests/container_deploy.sh
#
# With the argument acme the script runs only the part of the role that issues
# the certificates (the tags os, mariadb, dns and ssl, MAILSERVER_TAGS of
# docker/mailserver-converge.sh) and checks that Boulder issued the certificate
# (job "ACME test" of .github/workflows/tests-acme.yml).
#
# With the argument recursor the script runs only the part of the role that sets
# up the DNS service (the tags os, mariadb and dns) and checks that pdns,
# pdns-recursor and dnsdist run, that ports 5301 and 53 are served, and the DNS
# views (job "PowerDNS recursor test" of
# .github/workflows/tests-pdns-recursor.yml): a source in the LAN, on the
# loopback or the server itself gets the VPN names and recursion, a source
# outside gets the public names of the authoritative server only, REFUSED for
# the VPN names and no recursion. The sources are addresses added to the
# loopback of the test container and used with dig -b. Boulder joins the
# network in this mode too, because start_container needs its network and CA
# file.
#
# The certificates come from Boulder, the CA software of Let's Encrypt, in a
# second container on a Docker network with fixed addresses: the test domains
# cannot pass the validation of a real ACME server. The job starts Boulder
# before this script (.github/actions/boulder, in ${RUNNER_TEMP}/boulder). Its
# validators read the dns-01 challenge from the DNSDist of the test container
# through a DNS proxy, and lego trusts the CA of Boulder
# (lego_ca_certificates). The CA file is copied into the new container before it
# starts; the CA of Boulder is not in the system trust store of the container.
# The test names look like real ones (tests/extra_vars.yml): Boulder refuses
# names under a TLD that is not public.
#
# The network has an IPv6 subnet (a private fd00::/8 range, no route to the
# internet), so the test container has an IPv6 address like a real server. When
# Docker refuses it, the script goes on with IPv4 only: the role leaves out the
# DNS records of a missing IPv6 address, and the IPv6 views are not tested.
#
# On any error the script prints lines that start with "##### acme: " for both
# hosts (see diagnose_acme). While the configuration runs, wait_converged
# prints lines that start with "##### progress: " at every poll. tests/
# ci_log_to_json.py turns every "##### " line into an event, so they are at the
# top of the events of test-container.json, after the masking of
# tests/mask_log.sh. A line "##### name: FAILED ..." (a failed check) is also
# in the summary at the top of the JSON file.
set -Eeuo pipefail

mode="${1:-full}"
case "${mode}" in
full | acme | recursor) ;;
*)
	echo "usage: $0 [full|acme|recursor]" >&2
	exit 2
	;;
esac

image="${MAILSERVER_IMAGE:-ansible-mailserver:ci}"
name=testhost
# The limit of the wait for the configuration; the partial modes are short
wait_minutes=60
case "${mode}" in
acme) wait_minutes=35 ;;
recursor) wait_minutes=18 ;;
esac
vars_file=tests/extra_vars.yml
# The two values are plain scalars on one line of the file
host="$(sed -n 's/^mailserver_hostname: *//p' "${vars_file}")"
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
host="${host}.${domain}"
# The challenge names that tests/watch_challenge_txt.sh follows in the test
# container: the mail domain, the custom domains and their vpn names, and dyndns
custom_domains="$(awk '/^custom_domains:/ {f = 1; next} f && /^  - / {print $2; next} {f = 0}' "${vars_file}")"
challenge_names="_acme-challenge.dyndns.${domain}"
for challenge_domain in ${domain} ${custom_domains}; do
	challenge_names="${challenge_names} _acme-challenge.${challenge_domain} _acme-challenge.vpn.${challenge_domain}"
done

acme_net=ci-acme
acme_subnet=172.30.0.0/24
acme_ipv6_subnet=fd00:172:30::/64
boulder_ip=172.30.0.2
# The resolver of the validators of Boulder (tests/boulder-resolver); the same
# address is in .github/actions/boulder/action.yml
resolver_ip=172.30.0.3
host_ip=172.30.0.10
host_ipv6=fd00:172:30::10
# The tags of the acme mode: what ssl.yml needs (packages, MariaDB for
# PowerDNS, the DNS service, lego)
acme_tags=os,mariadb,dns,ssl
# The tags of the recursor mode: the same without lego
recursor_tags=os,mariadb,dns
# The VPN name of the DNS views test, in the zone vpn.<domain>. It is a name of
# its own: poweradmin.vpn.<domain> is in /etc/hosts of the server, which the
# recursor serves with the WireGuard address (export_etc_hosts)
vpn_zone="vpn.${domain}"
vpn_host="dns-views.vpn.${domain}"
vpn_ip=10.99.0.1
lan_source=10.99.0.7
outside_source=198.51.100.7
# Set by start_boulder when the network has IPv6
ip6_args=()
boulder_ca=/etc/boulder.minica.pem
# The extra vars win over the variable file and over the set_fact of the role.
# The certificate of the TLS port of Boulder is made for the name boulder.
extra_vars="{\"mailserver_no_log\": false, \"acme_directory\": \"https://boulder:4431/directory\", \"lego_ca_certificates\": \"${boulder_ca}\", \"lego_ca_server_name\": \"boulder\"}"
ca_file="$(mktemp)"
converge_started=0

# What the two hosts look like when something failed: the test container (the
# status of the NS and TXT answers of every DNS hop first, then the PowerDNS
# recursor, so that they are at the top of the events of the log) and the
# Boulder container. Every line starts with "##### acme: " and is at most
# 500 characters, which the JSON of the log keeps whole. Nothing here can fail
# the script; it only prints. The function runs in a subshell (the
# parentheses): its set +e and the removal of the trap must not reach the
# script, or the script would go on after the first failure. The dump of the
# recursor configuration leaves out every line with password, secret or key.
diagnose_acme() (
	trap - ERR
	set +e
	{
		echo 'testhost: TXT and NS of the challenge names from pdns, the recursor and DNSDist (the status of each hop first)'
		for challenge in "_acme-challenge.${domain}" "_acme-challenge.vpn.${domain}" "_acme-challenge.dyndns.${domain}"; do
			for endpoint in 127.0.0.1:5300 127.0.0.1:5301 "${host_ip}:53"; do
				for rrtype in NS TXT; do
					echo "${rrtype} ${challenge} at ${endpoint}"
					docker exec "${name}" dig "@${endpoint%:*}" -p "${endpoint##*:}" \
						+time=3 +tries=1 +noall +comments +answer "${rrtype}" "${challenge}" 2>&1 |
						grep -E 'status:|TXT| NS |timed out'
				done
			done
		done
		echo 'testhost: pdns-recursor status'
		docker exec "${name}" systemctl status pdns-recursor --no-pager -l 2>&1 |
			tail -n 12
		echo 'testhost: pdns-recursor journal (last 30 lines)'
		docker exec "${name}" journalctl -u pdns-recursor --no-pager -n 30 2>&1
		echo 'testhost: pdns_recursor started by hand (10 s)'
		docker exec "${name}" bash -c \
			'mkdir -p /tmp/recursor-test && timeout 10 /usr/sbin/pdns_recursor --socket-dir=/tmp/recursor-test --daemon=no --disable-syslog' 2>&1 |
			head -n 20
		echo 'testhost: packages'
		docker exec "${name}" rpm -q pdns pdns-recursor dnsdist 2>&1
		echo 'testhost: pdns-recursor configuration without comments'
		docker exec "${name}" bash -c \
			'cat /etc/pdns-recursor/recursor.conf /etc/pdns-recursor/recursor.d/* 2>&1 | grep -v "^ *#" | grep -v "^$" | grep -v -i -e password -e secret -e key'
		echo 'testhost: dnsdist status'
		docker exec "${name}" systemctl status dnsdist --no-pager -l 2>&1 |
			tail -n 8
		echo 'testhost: dnsdist journal (last 15 lines)'
		docker exec "${name}" journalctl -u dnsdist --no-pager -n 15 2>&1
		echo 'testhost: dnsdist configuration without comments'
		docker exec "${name}" bash -c \
			'grep -v "^ *--" /etc/dnsdist/dnsdist.conf 2>&1 | grep -v "^$"'
		echo 'testhost: pdns journal (last 10 lines)'
		docker exec "${name}" journalctl -u pdns --no-pager -n 10 2>&1
		echo 'testhost: TCP sockets'
		docker exec "${name}" ss -ltnp 2>&1
		echo 'testhost: UDP sockets (port 53)'
		docker exec "${name}" ss -lunp 2>&1
		echo 'boulder: log (last 60 lines)'
		docker logs --tail 60 boulder-run 2>&1 | cut -c 1-300
		echo 'boulder: state'
		docker inspect boulder-run -f '{{.State.Status}} exit={{.State.ExitCode}}'
		echo 'boulder: DoH of DNSDist, certificate on port 443 and the static resolvers of the validators'
		echo | openssl s_client -connect "${host_ip}:443" 2>&1 |
			openssl x509 -noout -subject -issuer -ext subjectAltName 2>&1
		grep -h -A1 dnsStaticResolvers "${RUNNER_TEMP}"/boulder/test/config*/va.json \
			"${RUNNER_TEMP}"/boulder/test/config*/remoteva-*.json 2>&1
		docker logs boulder-run 2>&1 | grep -i -e 'dns-query' -e 'x509' -e 'resolver' |
			tail -n 40 | cut -c 1-300
		echo 'network: containers and addresses'
		docker network inspect "${acme_net}" \
			-f '{{range .Containers}}{{.Name}}={{.IPv4Address}} {{.IPv6Address}} {{end}}'
		echo 'boulder: certificate of the directory (subject, issuer, names)'
		echo | openssl s_client -connect "${boulder_ip}:4431" \
			-servername boulder 2>/dev/null |
			openssl x509 -noout -subject -issuer -ext subjectAltName 2>&1
		echo 'host: directory with the Boulder CA'
		curl -sS --cacert "${ca_file}" \
			--resolve "boulder:4431:${boulder_ip}" \
			https://boulder:4431/directory 2>&1 | head -c 400
		echo
		echo 'testhost: CA file'
		docker exec "${name}" ls -l "${boulder_ca}" 2>&1
		echo 'testhost: hosts file, line of boulder'
		docker exec "${name}" grep boulder /etc/hosts 2>&1
		echo 'testhost: name lookup of boulder'
		docker exec "${name}" getent hosts boulder 2>&1
		echo 'testhost: directory with the Boulder CA'
		docker exec "${name}" curl -sS --cacert "${boulder_ca}" -o /dev/null \
			-w 'http=%{http_code}\n' https://boulder:4431/directory 2>&1
		echo 'testhost: resolv.conf'
		docker exec "${name}" cat /etc/resolv.conf 2>&1
		echo 'testhost: IPv4 routes'
		docker exec "${name}" ip -4 route 2>&1
		echo 'testhost: IPv6 addresses and routes'
		docker exec "${name}" ip -6 addr show scope global 2>&1
		docker exec "${name}" ip -6 route 2>&1
		echo 'testhost: TXT of the challenge names in pdns over time (the changes, with the time)'
		docker exec "${name}" tail -n 200 /var/log/challenge-txt.log 2>&1
		echo 'testhost: directory server, journal of the last 40 lines'
		docker exec "${name}" bash -c \
			'inst=$(ls -d /etc/dirsrv/slapd-* 2>/dev/null | head -n 1 | sed "s,.*/slapd-,,"); journalctl -u "dirsrv@${inst}" --no-pager -n 40 2>&1'
		echo 'testhost: directory server, unit settings and core pattern'
		docker exec "${name}" bash -c \
			'inst=$(ls -d /etc/dirsrv/slapd-* 2>/dev/null | head -n 1 | sed "s,.*/slapd-,,"); systemctl show "dirsrv@${inst}" -p ActiveState -p SubState -p Result -p ExecMainCode -p ExecMainStatus -p NRestarts -p LimitCORE -p NoNewPrivileges -p ProtectKernelTunables 2>&1; systemctl cat "dirsrv@${inst}" 2>&1 | grep -v "^#" | grep -v "^$"; cat /proc/sys/kernel/core_pattern'
		echo 'testhost: Kolab PHP packages and extensions'
		docker exec "${name}" bash -c \
			'rpm -q libkolabxml php-kolabformat libkolab php-kolab 2>&1; dnf versionlock list 2>&1 | grep -i kolab; php -v 2>&1 | head -n 1; php -m 2>&1 | grep -i kolab; ls /var/cache/mailserver-build 2>&1; ls /var/cache/mailserver-build/rpmbuild-*/RPMS/* 2>&1; dnf module list --enabled 2>&1 | grep -i -e php -e swig'
		echo 'testhost: PHP state (modules, versions, the php binary)'
		report_php_state
		echo 'testhost: Kolab source RPMs that the repositories name (repoquery)'
		docker exec "${name}" bash -c \
			'dnf -q repoquery --disablerepo="*-source" --qf "%{name}-%{version}-%{release}.%{arch} %{sourcerpm} %{repoid}" libkolabxml libkolab php-kolabformat php-kolab 2>&1 | sort -u | head -n 20; dnf -q repolist --all 2>&1 | grep -i kolab; for r in $(dnf -q repolist --all 2>&1 | awk "/kolab.*source/ {print \$1}"); do dnf -q repoquery --disablerepo="*" --enablerepo="${r}" --available libkolabxml libkolab 2>&1 | head -n 4; done; true'
		echo 'testhost: Kolab mirror, links of the CentOS_8 directory'
		docker exec "${name}" bash -c \
			'u=$(grep -h -m1 "^baseurl" /etc/yum.repos.d/*kolab*.repo 2>/dev/null | head -n 1 | cut -d= -f2 | tr -d " "); u=${u//\$basearch/x86_64}; echo "${u}"; curl -sL -m 20 "${u}" 2>&1 | grep -o "href=\"[^\"]*\"" | grep -i -e src -e kolab | head -n 40; curl -sL -m 20 -o /dev/null -w "src dir: %{http_code}\n" "${u%/}/src/"; true'
		echo 'testhost: error logs of Apache, Roundcube, iRony and Syncroton (last 25 lines each)'
		docker exec "${name}" bash -c \
			'for f in $(find /var/log/httpd /var/log/roundcubemail /var/log/iRony /var/log/syncroton /var/log/kolab-webadmin -maxdepth 1 -type f -name "*error*" -size +0 2>/dev/null); do echo "== ${f}"; tail -n 25 "${f}"; done; true'
		echo 'testhost: crashes (coredumpctl) and core files of the directory server'
		docker exec "${name}" bash -c \
			'coredumpctl --no-pager list 2>&1 | tail -n 3; ls -l /var/tmp/core.* 2>&1'
		echo 'testhost: backtrace of the newest core file of ns-slapd (gdb)'
		docker exec "${name}" bash -c \
			'core=$(ls -t /var/tmp/core.ns-slapd.* 2>/dev/null | head -n 1); [ -n "${core}" ] || { echo "no core file of ns-slapd"; exit 0; }; dnf -y -q install gdb 2>&1 | tail -n 3; dnf -y -q debuginfo-install 389-ds-base nss 2>&1 | tail -n 3; gdb -batch -ex "thread apply all bt 25" /usr/sbin/ns-slapd "${core}" 2>&1 | tail -n 80' 2>&1
		echo 'testhost: msg, stderr and stdout of the failure (last 10)'
		docker exec "${name}" journalctl -u mailserver-converge --no-pager 2>&1 |
			grep -o '"\(msg\|stderr\|stdout\)": "[^"]*"' | tail -n 10
	} 2>&1 | cut -c1-6000 | awk '
		/^(boulder|network|host): / || /^testhost: (CA file|hosts file|name lookup|directory with the Boulder|resolv\.conf|IPv[46])/ { topic = "boulder" }
		/^testhost: (pdns|dnsdist|packages|TCP|UDP|TXT)/ { topic = "dns" }
		/^testhost: (directory server|Kolab|error logs|crashes|backtrace|msg)/ { topic = "host" }
		{ print "##### acme-" (topic == "" ? "dns" : topic) ": " $0 }'
)
# The trap names the command that failed and its line first: a check such as
# check_extra_vars (grep -q) fails without a message, and the job then says
# only that the step failed. The line starts with "##### deploy: FAILED", so
# it is in the summary of the JSON log. The text of the trap is read when it
# fires, so BASH_COMMAND and LINENO are those of the failed command.
trap 'echo "##### deploy: FAILED at line ${LINENO}: ${BASH_COMMAND}" >&2; diagnose_acme' ERR

# The directories of docs/container.md that have to be persistent
paths=(
	/var/lib/mysql /var/lib/dirsrv /etc/dirsrv /var/lib/imap /var/spool/imap
	/var/spool/postfix /var/vmail /etc/letsencrypt /etc/opendkim
	/etc/wireguard /home /var/lib/mailserver-state /backup /etc/kolab
	/etc/roundcubemail /etc/iRony /etc/kolab-freebusy /etc/postfix
	/etc/opendmarc
)
volume_args=()
for path in "${paths[@]}"; do
	volume_args+=(-v "ci-$(echo "${path#/}" | tr '/' '-'):${path}")
done

# Boulder (started by the job before this script, the container boulder-run,
# with the DNS proxy boulder-doh of .github/actions/boulder) joins the network
# of the test with the address 172.30.0.2: its validators ask the DNS service of
# the test container for the TXT records of the challenge, so the address of the
# test container is fixed. The network gets an IPv6 subnet when Docker accepts
# it (ip6tables may be missing on a runner).
start_boulder() {
	# The job starts Boulder before this script; say what is there when it is not
	if ! docker inspect boulder-run >/dev/null 2>&1; then
		echo '##### acme: boulder-run does not exist; containers on the runner:' >&2
		docker ps -a --format '##### acme: {{.Names}} {{.Image}} {{.Status}}' >&2
		return 1
	fi
	docker ps -a --format '##### boulder: {{.Names}} {{.Image}} {{.Status}}'
	if docker network create --ipv6 --subnet "${acme_subnet}" \
		--subnet "${acme_ipv6_subnet}" "${acme_net}"; then
		ip6_args=(--ip6 "${host_ipv6}")
	else
		echo '##### network: Docker refused the IPv6 subnet, IPv4 only'
		docker network create --subnet "${acme_subnet}" "${acme_net}"
	fi
	docker network connect --ip "${boulder_ip}" --alias boulder \
		"${acme_net}" boulder-run
	# The resolver of the validators (tests/boulder-resolver; the image and the
	# certificate come from .github/actions/boulder): Unbound on this network.
	# DNSDist sees it as a public source, so it reaches the authoritative server
	# only, as the resolver of Let's Encrypt does. The test container does not
	# have to be up: Unbound asks it only when a validator asks.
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
	cp "${RUNNER_TEMP:?RUNNER_TEMP is the temporary directory of the runner}/boulder/test/certs/ipki/minica.pem" \
		"${ca_file}"
	chmod 0644 "${ca_file}"
}

# The extra vars go through the environment, as a user would give them with
# `docker run -e`; the value is the same as in the variable file, plus the
# ACME server of the test. The container is created, gets the CA file and
# then starts, so the file is there when lego runs. In the acme and recursor
# modes the tags limit the role to the part that the mode tests.
start_container() {
	local tag_args=()
	case "${mode}" in
	acme) tag_args=(-e "MAILSERVER_TAGS=${acme_tags}") ;;
	recursor) tag_args=(-e "MAILSERVER_TAGS=${recursor_tags}") ;;
	esac
	# The container uses the kernel of the runner, and wg-quick@wg0 of the role
	# needs the WireGuard module there. Ubuntu's AppArmor profile of wg-quick
	# also confines wg-quick in the container; the servers run AlmaLinux and
	# have no such profile (the VPN routing test does the same). The runner is
	# discarded after the job.
	for module in wireguard nf_tables nft_nat nft_masq iptable_nat ip6table_nat; do
		sudo modprobe "${module}" 2>/dev/null || true
	done
	if [ -e /etc/apparmor.d/wg-quick ]; then
		sudo apparmor_parser -R /etc/apparmor.d/wg-quick 2>/dev/null || true
	fi
	docker create --name "${name}" --hostname "${host}" --privileged \
		--network "${acme_net}" --ip "${host_ip}" \
		${ip6_args[@]+"${ip6_args[@]}"} \
		--add-host "boulder:${boulder_ip}" \
		--cgroupns=host --shm-size=2g --ulimit core=-1 --stop-signal=SIGRTMIN+3 \
		--tmpfs /run --tmpfs /run/lock --tmpfs /tmp \
		-v /sys/fs/cgroup:/sys/fs/cgroup:rw \
		-v "${PWD}/config:/config:ro" \
		-e "MAILSERVER_EXTRA_VARS=${extra_vars}" \
		${tag_args[@]+"${tag_args[@]}"} \
		"${volume_args[@]}" "${image}"
	docker cp "${ca_file}" "${name}:${boulder_ca}"
	docker cp tests/watch_challenge_txt.sh "${name}:/usr/local/bin/watch-challenge-txt"
	docker cp tests/doh_query.py "${name}:/usr/local/bin/doh-query"
	# The self-signed certificate of the DoH of DNSDist, which the validators of
	# Boulder trust (.github/actions/boulder); the paths are in
	# tests/extra_vars.yml. The role leaves existing files alone.
	docker cp "${RUNNER_TEMP}/doh-early/cert.pem" "${name}:/etc/dnsdist-doh-temporary.pem"
	docker cp "${RUNNER_TEMP}/doh-early/key.pem" "${name}:/etc/dnsdist-doh-temporary.key"
	docker start "${name}"
	# Writes the changes of the TXT records of the challenge names to a file,
	# which diagnose_acme prints; it starts to ask when dig is installed
	docker exec -d "${name}" bash -c \
		"bash /usr/local/bin/watch-challenge-txt ${challenge_names} > /var/log/challenge-txt.log 2>&1"
	# A crashed service leaves a core file in the container for the backtrace of
	# diagnose_acme. The pattern is a setting of the kernel, shared with the
	# runner, which is thrown away after the job; a failure here changes nothing.
	# The limit of the core size of the directory server is set here and not in
	# the role: a core file holds the memory of the server, keys included.
	docker exec "${name}" bash -c \
		'echo "/var/tmp/core.%e.%p" > /proc/sys/kernel/core_pattern' || true
	docker exec "${name}" bash -c \
		'mkdir -p /etc/systemd/system/dirsrv@.service.d && printf "[Service]\nLimitCORE=infinity\n" > /etc/systemd/system/dirsrv@.service.d/zz-test-core.conf && systemctl daemon-reload' || true
	# The users are LDAP entries that the tags of the acme mode never make (the
	# role makes no local accounts), but the check of the home directories in
	# tasks/httpd/main.yml needs them. Local accounts stand in; that check runs
	# after the DNS part, minutes after this.
	if [ "${mode}" = acme ]; then
		docker exec "${name}" useradd -m alice
		docker exec "${name}" useradd -m agnes
	fi
}

# The PHP of the test container: the DNF modules (enabled ones and the streams
# of php), the versions of php-common, Roundcube and Kolab, and which package
# owns the php binary. A fresh machine and the 2.x machine of the upgrade test
# (tests/upgrade) can be compared with it. It only prints (no prefix; the
# callers add one) and never fails.
report_php_state() {
	echo 'enabled DNF modules of php'
	docker exec "${name}" bash -c 'dnf -q module list --enabled 2>&1 | grep -i -e php -e "^Name"' 2>&1 || true
	echo 'streams of the php module'
	docker exec "${name}" bash -c 'dnf -q module list php 2>&1 | head -n 20' 2>&1 || true
	echo 'versions of php-common, Roundcube and Kolab'
	docker exec "${name}" rpm -q php-common roundcubemail kolab kolab-webclient 2>&1 || true
	echo 'the php binary'
	docker exec "${name}" bash -c 'command -v php; php -v 2>&1 | head -n 1; rpm -qf "$(command -v php)" 2>&1' 2>&1 || true
	echo 'installed PHP common and CLI packages'
	docker exec "${name}" bash -c 'rpm -qa "php*-common" "php*-cli" 2>&1 | sort' 2>&1 || true
}

# The IPv6 addresses and routes of the test container, for the log. It only
# prints; a container without IPv6 is fine for the role.
report_network() {
	{
		echo 'testhost: IPv6 addresses'
		docker exec "${name}" ip -6 addr show scope global || true
		echo 'testhost: IPv6 routes'
		docker exec "${name}" ip -6 route || true
	} 2>&1 | cut -c1-480 | sed 's/^/##### network: /' || true
}

# What the configuration is doing now: the seconds since the start, the last
# task that ansible printed, the last line of the journal and the two busiest
# processes. It only prints and never fails.
report_progress() {
	local task last busy
	task="$(docker exec "${name}" journalctl -u mailserver-converge --no-pager \
		-n 400 -o cat 2>/dev/null | grep -E '^(TASK|RUNNING HANDLER)' |
		tail -n 1 | cut -c1-200)" || true
	last="$(docker exec "${name}" journalctl -u mailserver-converge --no-pager \
		-n 1 -o cat 2>/dev/null | cut -c1-200)" || true
	busy="$(docker exec "${name}" ps -eo etime,pcpu,args --sort=-pcpu \
		2>/dev/null | sed -n '2,3p' | cut -c1-120 | tr '\n' ';')" || true
	echo "##### progress: $((SECONDS - converge_started)) s, task: ${task:-none yet}"
	echo "##### progress: last line: ${last:-none}"
	echo "##### progress: busiest: ${busy:-unknown}"
	report_runner
	case "${task}" in
	*recursor* | *DNSDist* | *dnsdist* | *pdns*) report_dns_units ;;
	esac
}

# The runner at the time of a poll, with the UTC time: a job that ends in the
# middle of a task (all of them at the same second, say) shows in the last line
# of this kind what the machine looked like, and when. It only prints.
report_runner() {
	local load memory disk
	load="$(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null)" || true
	memory="$(free -m 2>/dev/null | awk '/^Mem:/ { print "free=" $4 " available=" $7 " of " $2 " MB" }')" || true
	disk="$(df -h / 2>/dev/null | awk 'NR == 2 { print $4 " free, " $5 " used" }')" || true
	echo "##### progress: runner: $(date -u +%H:%M:%S) UTC, load ${load:-?}, memory ${memory:-?}, disk ${disk:-?}"
}

# The DNS services of the test container while a task waits for them: their
# state, the sockets of the recursor (5301) and DNSDist (53), and the last
# lines of their journals. A recursor that needs minutes to answer after a
# restart shows here what it is doing. It only prints.
report_dns_units() {
	local unit
	echo "##### progress: dns units: $(docker exec "${name}" systemctl is-active pdns pdns-recursor dnsdist 2>&1 | tr '\n' ' ')"
	echo "##### progress: dns sockets: $(docker exec "${name}" bash -c "ss -lunp 2>/dev/null | grep -E ':(53|5301) ' | awk '{print \$5, \$7}'" 2>&1 | tr '\n' ';' | cut -c1-300)"
	for unit in pdns pdns-recursor dnsdist; do
		docker exec "${name}" journalctl -u "${unit}" --no-pager -n 3 -o cat 2>&1 |
			cut -c1-200 | sed "s/^/##### progress: ${unit}: /" || true
	done
}

wait_converged() {
	local deadline state running
	converge_started="${SECONDS}"
	deadline=$((SECONDS + wait_minutes * 60))
	echo "Waiting up to ${wait_minutes} minutes for mailserver-converge.service"
	while [ "${SECONDS}" -lt "${deadline}" ]; do
		running="$(docker inspect -f '{{.State.Running}}' "${name}")"
		if [ "${running}" != true ]; then
			echo 'The container stopped' >&2
			return 1
		fi
		state="$(docker exec "${name}" systemctl is-active \
			mailserver-converge.service || true)"
		echo "mailserver-converge.service: ${state} after $((SECONDS - converge_started)) s"
		case "${state}" in
		active) return 0 ;;
		failed) return 1 ;;
		esac
		report_progress
		sleep 30
	done
	echo 'The configuration did not finish in time' >&2
	return 1
}

check_services() {
	docker exec "${name}" systemctl is-active postfix cyrus-imapd httpd mariadb
}

# The recursor mode: the three DNS services run, the recursor listens on port
# 5301 and DNSDist on port 53, where Boulder asks for the TXT records of the
# challenge
check_recursor() {
	docker exec "${name}" systemctl is-active pdns pdns-recursor dnsdist
	docker exec "${name}" bash -c 'ss -lun | grep -q ":5301 "'
	docker exec "${name}" bash -c 'ss -lun | grep -q ":53 "'
}

# One answer of dig, from the source address given: the header comments (status
# and flags) and the answer section. A dig that gets no answer fails the test.
# The transport of the checks: udp, tcp (dig +tcp) or doh (a POST of the
# message to doh_url, from the source address, to the address that is the
# server; doh_name is the name of the URL when it is not that address, so that
# Apache picks the vhost). The same checks run for each of them.
view_transport=udp
doh_url=''
doh_name=''

dig_view() {
	local resolve=''
	case "${view_transport}" in
	doh)
		if [ -n "${doh_name}" ]; then
			resolve="--resolve ${doh_name}:443:$2"
		fi
		# curl -S prints its error (a refused connection, a TLS error) and the
		# status of the pipeline is dropped, so that the error is in the output
		# that the checks show; they fail on the missing answer
		docker exec "${name}" bash -c \
			"rm -f /tmp/doh-body; python3.12 /usr/local/bin/doh-query build '$3' '$4' | curl -skS --http2 --max-time 10 --interface '$1' ${resolve} -H 'content-type: application/dns-message' --data-binary @- -o /tmp/doh-body -w 'doh-reply: http %{http_code}, %{content_type}, %{size_download} bytes\\n' '${doh_url}'; python3.12 /usr/local/bin/doh-query show < /tmp/doh-body || { echo 'doh-reply: not a DNS message, first bytes:'; head -c 300 /tmp/doh-body | tr -c '[:print:]\\n' '.'; echo; }; true" 2>&1
		;;
	tcp)
		docker exec "${name}" dig +tcp -b "$1" "@$2" +time=5 +tries=2 +noall \
			+comments +answer "$3" "$4" 2>&1
		;;
	*)
		docker exec "${name}" dig -b "$1" "@$2" +time=5 +tries=2 +noall \
			+comments +answer "$3" "$4" 2>&1
		;;
	esac
}

show_view() {
	local line
	while IFS= read -r line; do
		echo "##### dns-views: $1: ${line}"
	done <<<"$2"
}

# A failed check names itself and the status that dig got, so that the summary
# of the JSON log shows it
expect() {
	local got
	got="$(grep -o 'status: [A-Z]*' <<<"$2" | head -n 1 || true)"
	if ! grep -Eq -- "$3" <<<"$2"; then
		echo "##### dns-views: FAILED $1: expected $3, got: ${got:-no status}" >&2
		return 1
	fi
	echo "##### dns-views: ok $1"
}

reject() {
	if grep -Eq -- "$3" <<<"$2"; then
		echo "##### dns-views: FAILED $1: unexpected $3" >&2
		return 1
	fi
	echo "##### dns-views: ok $1"
}

# The views of one address family: a LAN source gets the VPN name from the
# recursor (the ra flag), an outside source gets the public zone from the
# authoritative server (the aa flag, no ra), is refused the VPN name and its
# zone address, reads what an ACME server reads (the challenge name, SOA, NS
# and CAA of the VPN zone) and gets no recursion for another domain
check_view_set() {
	local lan="$1" outside="$2" server="$3" out
	out="$(dig_view "${lan}" "${server}" "${vpn_host}" A)"
	show_view "LAN ${lan} asks for the VPN name" "${out}"
	expect "LAN ${lan} gets the VPN name" "${out}" "${vpn_ip}"
	expect "LAN ${lan} is answered by the recursor" "${out}" \
		'flags:[a-z ]* ra[ ;]'
	out="$(dig_view "${outside}" "${server}" "${domain}" SOA)"
	show_view "outside ${outside} asks for the public zone" "${out}"
	expect "outside ${outside} gets the public zone" "${out}" 'status: NOERROR'
	expect "outside ${outside} gets an authoritative answer" "${out}" \
		'flags:[a-z ]* aa[ ;]'
	reject "outside ${outside} gets no recursion flag" "${out}" \
		'flags:[a-z ]* ra[ ;]'
	out="$(dig_view "${outside}" "${server}" "${vpn_host}" A)"
	show_view "outside ${outside} asks for the VPN name" "${out}"
	expect "outside ${outside} is refused the VPN name" "${out}" \
		'status: REFUSED'
	out="$(dig_view "${outside}" "${server}" "${vpn_zone}" A)"
	show_view "outside ${outside} asks for the address of the VPN zone" "${out}"
	expect "outside ${outside} is refused the address of the VPN zone" "${out}" \
		'status: REFUSED'
	# What a public ACME server reads for a certificate of a VPN name
	out="$(dig_view "${outside}" "${server}" "_acme-challenge.${vpn_zone}" TXT)"
	show_view "outside ${outside} asks for the challenge name of the VPN zone" "${out}"
	# The zone may hold a CNAME for the challenge name (the answer then is the
	# CNAME, as in the CI log) or the TXT of this test; both come from the
	# authoritative server, which is what the check is about.
	expect "outside ${outside} reads the challenge name of the VPN zone" "${out}" \
		'views-test|IN[[:space:]]+CNAME'
	expect "outside ${outside} gets it from the authoritative server" "${out}" \
		'flags:[a-z ]* aa[ ;]'
	for type in SOA NS CAA; do
		out="$(dig_view "${outside}" "${server}" "${vpn_zone}" "${type}")"
		show_view "outside ${outside} asks for the ${type} of the VPN zone" "${out}"
		expect "outside ${outside} may read the ${type} of the VPN zone" "${out}" \
			'status: NOERROR'
	done
	out="$(dig_view "${outside}" "${server}" example.com A)"
	show_view "outside ${outside} asks for another domain" "${out}"
	expect "outside ${outside} gets no recursion" "${out}" 'status: REFUSED'
}

# The views over one transport (udp, tcp or doh): the first argument, then the
# arguments of check_view_set
check_views_over() {
	view_transport="$1"
	shift
	echo "##### dns-views: --- ${view_transport} ${doh_url} ---"
	check_view_set "$@"
	view_transport=udp
}

# The VPN name and the challenge name of the test, in the zone vpn.<domain> of
# the authoritative server, and the two source addresses on the loopback
prepare_views() {
	docker exec "${name}" bash -c \
		"pdnsutil list-zone '${vpn_zone}' >/dev/null 2>&1 || pdnsutil create-zone '${vpn_zone}' 'ns.${domain}.'"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" "${vpn_host}." \
		A 3600 "${vpn_ip}"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" \
		"_acme-challenge.${vpn_zone}." TXT 60 '"views-test"'
	docker exec "${name}" ip addr add 10.99.0.7/32 dev lo || true
	docker exec "${name}" ip addr add 198.51.100.7/32 dev lo || true
}

# The deployment mode: Apache serves DoH with the certificate of the server, at
# the path on the host name and on the mail domain and the custom domains, and
# at the root of the subdomain of each of them. The views are the same as for
# plain DNS: a source in the VPN pool style (internal) gets the recursor and the
# VPN name, a public source the authoritative server only. Apache sets the
# source of the query from the peer address, which the checks choose with
# curl --interface. The certificate is not checked (curl -k); the names pick
# the vhosts (--resolve).
check_doh_views() {
	local domain_name
	prepare_views
	for domain_name in "${domain}" ${custom_domains}; do
		doh_name="${domain_name}"
		doh_url="https://${doh_name}/dns-query"
		check_views_over doh 10.99.0.7 198.51.100.7 "${host_ip}"
	done
	doh_name="${host}"
	doh_url="https://${host}/dns-query"
	check_views_over doh 10.99.0.7 198.51.100.7 "${host_ip}"
}

# dyndns-sync (templates/dyndns/dyndns-sync.sh.j2) has run once at the end of
# the role. tests/dyndns_sync_check.sh reads what it wrote, adds a record to a
# dyndns zone and runs the service again; every line it prints is "ok ..." or
# "fail ...". The file names are the ones of defaults/main.yml.
check_dyndns_sync() {
	local admin admin_inc all_inc list out line
	admin="$(sed -n 's/^mailserver_admin_user: *//p' "${vars_file}")"
	admin_inc="$(sed -n 's/^dyndns_forward_dns_file: *//p' defaults/main.yml)"
	all_inc="$(sed -n 's/^dyndns_forward_dns_all_file: *//p' defaults/main.yml)"
	list="$(sed -n 's/^dyndns_addresses_file: *//p' defaults/main.yml)"
	docker cp tests/dyndns_sync_check.sh "${name}:/usr/local/bin/dyndns-sync-check"
	out="$(docker exec "${name}" bash /usr/local/bin/dyndns-sync-check \
		"${domain}" "${admin}" "${admin_inc}" "${all_inc}" "${list}" 2>&1)"
	while IFS= read -r line; do
		echo "##### dyndns-sync: ${line}"
	done <<<"${out}"
	! grep -q '^fail ' <<<"${out}"
}

# The DNS views of the recursor mode. The test creates the VPN name in the
# zone vpn.<domain> of the authoritative server, puts the source addresses on
# the loopback of the container (a LAN address, an address that is in no
# private range, and the same two for IPv6; the second pair only when the
# network has IPv6) and asks DNSDist on the address of the container. Before
# the views, three checks look up the SOA of an ACME challenge name from the
# authoritative server, the recursor and DNSDist, in that order: the path that
# lego uses (--dns.resolvers is the address of the server), where the ACME and
# container jobs got SERVFAIL. The first of them that fails names the hop.
check_dns_views() {
	local out addr port
	docker exec "${name}" dnf -y -q install bind-utils
	docker exec "${name}" bash -c \
		"pdnsutil list-zone '${vpn_zone}' >/dev/null 2>&1 || pdnsutil create-zone '${vpn_zone}' 'ns.${domain}.'"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" "${vpn_host}." \
		A 3600 "${vpn_ip}"
	docker exec "${name}" pdnsutil replace-rrset "${vpn_zone}" \
		"_acme-challenge.${vpn_zone}." TXT 60 '"views-test"'
	printf '%s\n' '127.0.0.1 5300' '127.0.0.1 5301' "${host_ip} 53" |
		while read -r addr port; do
			out="$(docker exec "${name}" dig "@${addr}" -p "${port}" +time=5 \
				+tries=1 +noall +comments +answer +authority SOA \
				"_acme-challenge.${domain}" 2>&1 || true)"
			show_view "SOA of the ACME name from ${addr} port ${port}" "${out}"
			expect "the SOA of the ACME name from ${addr} port ${port}" \
				"${out}" 'status: (NOERROR|NXDOMAIN)'
		done
	docker exec "${name}" ip addr add "${lan_source}/32" dev lo
	docker exec "${name}" ip addr add "${outside_source}/32" dev lo
	check_port_443_sources
	check_views_over udp "${lan_source}" "${outside_source}" "${host_ip}"
	check_views_over tcp "${lan_source}" "${outside_source}" "${host_ip}"
	# Apache is not there in this mode: DNSDist answers DoH itself, on port 443
	# of the address, with its temporary certificate, and sees the real peer
	doh_url="https://${host_ip}/dns-query"
	doh_name=''
	check_views_over doh 10.99.0.7 198.51.100.7 "${host_ip}"
	out="$(docker exec "${name}" dig @127.0.0.1 +time=5 +tries=2 +noall \
		+comments +answer "${vpn_host}" A 2>&1)"
	show_view 'loopback asks for the VPN name' "${out}"
	expect 'loopback gets the VPN name' "${out}" "${vpn_ip}"
	out="$(docker exec "${name}" dig "@${host_ip}" +time=5 +tries=2 +noall \
		+comments +answer "${vpn_host}" A 2>&1)"
	show_view 'the server itself asks for the VPN name' "${out}"
	expect 'the server itself gets the VPN name' "${out}" "${vpn_ip}"
	if [ "${#ip6_args[@]}" -gt 0 ]; then
		docker exec "${name}" ip -6 addr add fd99::7/128 dev lo
		docker exec "${name}" ip -6 addr add 2001:db8::7/128 dev lo
		check_views_over udp fd99::7 2001:db8::7 "${host_ipv6}"
		check_views_over tcp fd99::7 2001:db8::7 "${host_ipv6}"
		out="$(docker exec "${name}" dig @::1 +time=5 +tries=2 +noall \
			+comments +answer "${vpn_host}" A 2>&1)"
		show_view 'IPv6 loopback asks for the VPN name' "${out}"
		expect 'IPv6 loopback gets the VPN name' "${out}" "${vpn_ip}"
	else
		echo '##### dns-views: no IPv6 in this network, IPv6 views not tested'
	fi
	out="$(dig_view "${host_ip}" "${host_ip}" "_acme-challenge.${domain}" SOA || true)"
	expect 'the server resolves an ACME name through DNSDist' "${out}" \
		'status: (NOERROR|NXDOMAIN)'
}

# TCP port 443 of the address of the container from the default source, the LAN
# source and the outside source of the views test (addresses on the loopback).
# A source that cannot connect names itself; the same probe runs alone, without
# the role, in tests/lan_source_443_container.sh. Any HTTP answer counts: it is
# the connection that is probed. A line "##### lan-source: FAILED" is a failed
# probe (tests/ci_log_to_json.py).
check_port_443_sources() {
	local source out failed=0
	for source in default "${lan_source}" "${outside_source}"; do
		if out="$(docker exec "${name}" bash -c \
			"curl -skS -o /dev/null --connect-timeout 5 --max-time 8 -w 'http=%{http_code}' \$([ '${source}' = default ] || echo --interface '${source}') 'https://${host_ip}/'" 2>&1)"; then
			echo "##### lan-source: ok ${source} to ${host_ip}:443 ${out}"
		else
			echo "##### lan-source: FAILED ${source} to ${host_ip}:443 ${out}"
			failed=1
		fi
	done
	[ "${failed}" -eq 0 ]
}

# The acme mode: lego has issued the certificate of the main domain, and Boulder
# is the issuer: the Common Name is the domain, as with Let's Encrypt (Pebble
# dropped it), and the certificate is not self-signed
check_certificate() {
	local cert="/etc/letsencrypt/certificates/${domain}.crt" subject issuer
	docker exec "${name}" test -s "${cert}"
	subject="$(docker exec "${name}" openssl x509 -in "${cert}" -noout \
		-subject -nameopt RFC2253)"
	issuer="$(docker exec "${name}" openssl x509 -in "${cert}" -noout \
		-issuer -nameopt RFC2253)"
	echo "${subject}"
	echo "${issuer}"
	grep -qx "subject=CN=${domain}" <<<"${subject}"
	[ "${subject#subject=}" != "${issuer#issuer=}" ]
}

# Shows how Apache serves the Kolab web components: the snippets that the
# Kolab packages put in /etc/httpd/conf.d, the aliases and virtual hosts, and
# the HTTP status of the paths of the components on the Kolab virtual host.
# It only prints (every line starts with kolab-web:) and never fails the test:
# which snippets the packages install is what it is there to show.
report_kolab_web() {
	local path
	echo 'kolab-web: snippets in /etc/httpd/conf.d'
	docker exec "${name}" ls -l /etc/httpd/conf.d || true
	echo 'kolab-web: aliases in /etc/httpd/conf.d and the virtual hosts'
	docker exec "${name}" bash -c \
		'grep -rn -E "^[[:space:]]*Alias" /etc/httpd/conf.d; httpd -S 2>&1' ||
		true
	echo 'kolab-web: HTTP status of the paths on the Kolab virtual host'
	for path in / /roundcubemail/ /iRony/ /chwala/ /freebusy/ \
		/kolab-webadmin/ /Microsoft-Server-ActiveSync \
		/.well-known/caldav /.well-known/carddav; do
		docker exec "${name}" curl -sk -o /dev/null \
			--resolve "kolab.${domain}:443:127.0.0.1" \
			-w "kolab-web: %{http_code} ${path}\n" \
			"https://kolab.${domain}${path}" ||
			echo "kolab-web: no answer ${path}"
	done
}

# The service has to have received the extra vars from the environment
check_extra_vars() {
	local journal
	journal="$(docker exec "${name}" journalctl -u mailserver-converge \
		--no-pager)"
	grep -q 'Using extra vars from MAILSERVER_EXTRA_VARS' <<<"${journal}"
}

# After the setup the input must not be reachable in the container any more:
# not the variable files, and not the extra vars in the environment of systemd
check_input_hidden() {
	local environment
	if docker exec "${name}" test -e /config/vars.yml; then
		echo '/config/vars.yml is still reachable' >&2
		return 1
	fi
	environment="$(docker exec "${name}" systemctl show-environment)"
	if grep -q MAILSERVER_EXTRA_VARS <<<"${environment}"; then
		echo 'MAILSERVER_EXTRA_VARS is still in the environment of systemd' >&2
		return 1
	fi
}

markers=(
	/home/persistence-marker
	/var/lib/mysql/persistence-marker
	/var/lib/imap/persistence-marker
)

mkdir -p config
cp "${vars_file}" config/vars.yml

start_boulder
start_container
report_network
wait_converged
check_extra_vars
check_input_hidden

if [ "${mode}" = recursor ]; then
	check_recursor
	echo 'The PowerDNS recursor runs and port 53 is served'
	check_dns_views
	echo 'The DNS views are as intended'
	rm -f "${ca_file}"
	exit 0
fi

if [ "${mode}" = acme ]; then
	check_certificate
	echo 'Boulder issued the certificate'
	rm -f "${ca_file}"
	exit 0
fi

check_services
check_doh_views
echo 'DNS over HTTPS answers as intended on every name'
check_dyndns_sync
echo 'dyndns-sync wrote its files and picked up a new record'
report_php_state 2>&1 | sed 's/^/##### php-state: /' || true
report_kolab_web
docker exec "${name}" touch "${markers[@]}"
secrets_before="$(docker exec "${name}" \
	sha256sum /var/lib/mailserver-state/secrets.yml)"

docker stop --timeout 120 "${name}"
docker rm "${name}"

start_container
report_network
wait_converged
check_input_hidden
check_services
docker exec "${name}" ls "${markers[@]}"
secrets_after="$(docker exec "${name}" \
	sha256sum /var/lib/mailserver-state/secrets.yml)"
[ "${secrets_before}" = "${secrets_after}" ]
echo 'The data and the generated passwords survived the new container'

# The network stays: the test container is still attached to it, and the job
# reads the journal of the container afterwards. Boulder is not stopped: the
# runner is discarded after the job. To clean up by hand:
#   docker rm -f testhost boulder-doh boulder-run && docker network rm ci-acme
rm -f "${ca_file}"
