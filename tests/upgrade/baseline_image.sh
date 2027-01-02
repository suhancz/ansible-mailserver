#!/bin/bash
# Saves and restores the deployed 2.x container of the baseline job of
# .github/workflows/upgrade-test.yml, so that an unchanged 2.x branch does not
# need the full deploy again. The image is keyed on the commit of the 2.x
# branch; a changed 2.x branch has another key and is built and deployed in
# full.
#   baseline_image.sh save IMAGE     after the deploy: stop, commit, push, start
#   baseline_image.sh restore IMAGE  start the saved container like the deploy
# Run it from the root of the repository, after the checkout of the 2.x role in
# old/. Never run this on a real server.
#
# The state of the role is in the container, except the volume with the
# generated passwords (/var/lib/mailserver-state): save copies it into the
# image, restore puts it back on a new volume. The input of the role is hidden
# after the first run (docker/mailserver-converge.sh of the 2.x role), so the
# restored container starts without it and does not run the role again.
set -Eeuo pipefail

mode="${1:-}"
image="${2:-}"
if [ -z "${image}" ]; then
	echo "usage: $0 save|restore IMAGE" >&2
	exit 2
fi

name=testhost
vars_file=old/tests/extra_vars.yml
host="$(sed -n 's/^mailserver_hostname: *//p' "${vars_file}")"
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
host="${host}.${domain}"

# The names and addresses are those of tests/container_deploy.sh of the 2.x
# role. Boulder is started by the job (.github/actions/boulder, the container
# boulder-run, with doh-upstream 172.30.0.10:53); restore joins it to the
# network of the test, like start_boulder of that script.
# The resolver forwards the zones of the 2.x machine and those of the new role:
# the new role also asks Boulder for mailserver-ci.com and mailserver-ci.info
# (tests/upgrade/extra_vars.yml), which the 2.x variables do not list; without
# them the validators get NXDOMAIN for the challenge names of both.
new_vars_file=tests/upgrade/extra_vars.yml
custom_domains="$(awk 'FNR == 1 {f = 0}
	/^custom_domains:/ {f = 1; next} f && /^  - / {print $2; next} {f = 0}' \
	"${vars_file}" "${new_vars_file}" | sort -u | tr '\n' ' ')"
acme_net=ci-acme
acme_subnet=172.30.0.0/24
acme_ipv6_subnet=fd00:172:30::/64
boulder_ip=172.30.0.2
resolver_ip=172.30.0.3
host_ip=172.30.0.10
host_ipv6=fd00:172:30::10
boulder_ca=/etc/boulder.minica.pem
services=(mariadb postfix dovecot httpd fail2ban opendkim opendmarc)

# mailserver-converge.service is a oneshot unit: active when it succeeded
wait_converge() {
	local state=unknown
	for _ in $(seq 90); do
		state="$(docker exec "${name}" systemctl is-active mailserver-converge \
			2>/dev/null || true)"
		case "${state}" in
		active) return 0 ;;
		failed) break ;;
		esac
		sleep 10
	done
	echo "##### baseline: mailserver-converge is ${state}"
	return 1
}

wait_services() {
	local unit
	for unit in "${services[@]}"; do
		for _ in $(seq 60); do
			if docker exec "${name}" systemctl is-active --quiet "${unit}"; then
				echo "##### service ${unit}: ok"
				continue 2
			fi
			sleep 5
		done
		echo "##### baseline: ${unit} is not active"
		return 1
	done
}

save() {
	trap 'docker start "${name}" >/dev/null 2>&1 || true' ERR
	docker exec "${name}" bash -c \
		'rm -rf /opt/baseline-state && cp -a /var/lib/mailserver-state /opt/baseline-state'
	# A clean stop of systemd, so that MariaDB and the others close their files
	docker stop -t 300 "${name}"
	# The environment variable with the input of the role is emptied: the
	# restored container does not run the role again
	docker commit --change 'ENV MAILSERVER_EXTRA_VARS=' "${name}" "${image}"
	docker push "${image}"
	docker start "${name}"
	wait_converge
	wait_services
	echo "##### baseline: saved ${image}"
}

restore() {
	local ca_file module
	local ip6_args=()
	ca_file="$(mktemp)"
	if docker network create --ipv6 --subnet "${acme_subnet}" \
		--subnet "${acme_ipv6_subnet}" "${acme_net}"; then
		ip6_args=(--ip6 "${host_ipv6}")
	else
		echo '##### network: Docker refused the IPv6 subnet, IPv4 only'
		docker network create --subnet "${acme_subnet}" "${acme_net}"
	fi
	# Boulder and the resolver of its validators, as start_boulder of
	# tests/container_deploy.sh does; the job started boulder-run before
	docker network connect --ip "${boulder_ip}" --alias boulder \
		"${acme_net}" boulder-run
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
	chmod 0644 "${ca_file}"
	for module in wireguard nf_tables nft_nat nft_masq iptable_nat ip6table_nat; do
		sudo modprobe "${module}" 2>/dev/null || true
	done
	if [ -e /etc/apparmor.d/wg-quick ]; then
		sudo apparmor_parser -R /etc/apparmor.d/wg-quick 2>/dev/null || true
	fi
	docker volume create ci-state >/dev/null
	docker run --rm --entrypoint cp -v ci-state:/s "${image}" \
		-a /opt/baseline-state/. /s/
	docker create --name "${name}" --hostname "${host}" --privileged \
		--network "${acme_net}" --ip "${host_ip}" \
		${ip6_args[@]+"${ip6_args[@]}"} \
		--add-host "boulder:${boulder_ip}" \
		--cgroupns=host --shm-size=2g --stop-signal=SIGRTMIN+3 \
		--tmpfs /run --tmpfs /run/lock --tmpfs /tmp \
		-v /sys/fs/cgroup:/sys/fs/cgroup:rw \
		-v ci-state:/var/lib/mailserver-state \
		"${image}"
	docker cp "${ca_file}" "${name}:${boulder_ca}"
	# The early DoH certificate of DNSDist, made by the job before Boulder
	# started (the new role needs it, dns_over_https_before_certificate)
	docker cp "${RUNNER_TEMP}/doh-early/cert.pem" \
		"${name}:/etc/dnsdist-doh-temporary.pem"
	docker cp "${RUNNER_TEMP}/doh-early/key.pem" \
		"${name}:/etc/dnsdist-doh-temporary.key"
	docker start "${name}"
	wait_converge
	wait_services
	echo "##### baseline: restored ${image}"
}

case "${mode}" in
save) save ;;
restore) restore ;;
*)
	echo "usage: $0 save|restore IMAGE" >&2
	exit 2
	;;
esac
