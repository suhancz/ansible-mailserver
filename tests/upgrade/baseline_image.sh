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

pebble_image=ghcr.io/letsencrypt/pebble:latest
acme_net=ci-acme
acme_subnet=172.30.0.0/24
pebble_ip=172.30.0.2
host_ip=172.30.0.10
services=(mariadb postfix dovecot httpd fail2ban opendkim opendmarc)

# mailserver-converge.service is a oneshot unit: active when it succeeded
wait_converge() {
	local state=unknown i
	for i in $(seq 90); do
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
	local unit i
	for unit in "${services[@]}"; do
		for i in $(seq 60); do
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
	ca_file="$(mktemp)"
	docker network create --subnet "${acme_subnet}" "${acme_net}"
	docker run -d --name pebble --network "${acme_net}" --ip "${pebble_ip}" \
		-e PEBBLE_VA_NOSLEEP=1 "${pebble_image}" \
		-config /test/config/pebble-config.json -dnsserver "${host_ip}:53"
	curl -ksf --retry 30 --retry-all-errors --retry-delay 2 -o /dev/null \
		"https://${pebble_ip}:14000/dir"
	docker cp pebble:/test/certs/pebble.minica.pem "${ca_file}"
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
		--add-host "pebble:${pebble_ip}" \
		--cgroupns=host --shm-size=2g --stop-signal=SIGRTMIN+3 \
		--tmpfs /run --tmpfs /run/lock --tmpfs /tmp \
		-v /sys/fs/cgroup:/sys/fs/cgroup:rw \
		-v ci-state:/var/lib/mailserver-state \
		"${image}"
	docker cp "${ca_file}" "${name}:/etc/pebble.minica.pem"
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
