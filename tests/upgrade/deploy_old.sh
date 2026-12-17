#!/bin/bash
# Deploys the 2.x role (the checkout of main in old/) in a privileged systemd
# container with Pebble as the ACME server, then records the addresses that the
# machine serves (record_urls.sh). Job "baseline" of
# .github/workflows/upgrade-test.yml. Run it from the root of the repository of
# feature/kolab, with the checkout of main in old/. Never run this on a real
# server. TEMPORARY: deleted before the merge of PR #65 (todo/upgrade-test.md).
#
# main has no Dockerfile and no install.sh, so the container is the plain
# AlmaLinux 8 init image and the role runs as on any server: Python 3.12, the
# latest ansible-core and the collections of old/collections/requirements.yml,
# then ansible-playbook with the role in /roles. Lines that start with
# "##### upgrade: " are events of the log (tests/ci_log_to_json.py).
set -Eeuo pipefail

name=oldhost
net=ci-upgrade
subnet=172.31.0.0/24
pebble_ip=172.31.0.2
host_ip=172.31.0.10
pebble_image=ghcr.io/letsencrypt/pebble:latest
pebble_ca=/etc/pebble.minica.pem
vars_file=tests/upgrade/old_vars.yml
host="$(sed -n 's/^mailserver_hostname: *//p' "${vars_file}")"
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
ca_file="$(mktemp)"

event() { echo "##### upgrade: $*"; }

diagnose() (
	trap - ERR
	set +e
	{
		echo 'old host: failed units'
		docker exec "${name}" systemctl --failed --no-pager 2>&1 | head -n 30
		echo 'old host: TCP and UDP sockets on port 53 and 8081'
		docker exec "${name}" bash -c 'ss -lntu | grep -E ":(53|8081) "' 2>&1
		echo 'old host: lego and certificates'
		docker exec "${name}" bash -c 'ls -l /etc/letsencrypt/certificates 2>&1; command -v lego' 2>&1
		echo 'pebble: log (last 40 lines)'
		docker logs --tail 40 pebble 2>&1
	} 2>&1 | cut -c1-480 | sed 's/^/##### upgrade: diagnosis: /'
)
trap diagnose ERR

event "start the ACME test server and the container"
docker network create --subnet "${subnet}" "${net}"
docker run -d --name pebble --network "${net}" --ip "${pebble_ip}" \
	-e PEBBLE_VA_NOSLEEP=1 "${pebble_image}" \
	-config /test/config/pebble-config.json -dnsserver "${host_ip}:53"
curl -ksf --retry 30 --retry-all-errors --retry-delay 2 -o /dev/null \
	"https://${pebble_ip}:14000/dir"
docker cp pebble:/test/certs/pebble.minica.pem "${ca_file}"
chmod 0644 "${ca_file}"

docker run -d --name "${name}" --hostname "${host}.${domain}" --privileged \
	--network "${net}" --ip "${host_ip}" --add-host "pebble:${pebble_ip}" \
	--cgroupns=host --shm-size=2g -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
	-v "${PWD}/old:/roles/ansible_mailserver:ro" \
	quay.io/almalinuxorg/8-init:latest
docker cp "${ca_file}" "${name}:${pebble_ca}"
docker cp "${vars_file}" "${name}:/root/old_vars.yml"
docker cp tests/upgrade/record_urls.sh "${name}:/root/record_urls.sh"
for _ in $(seq 1 60); do
	state="$(docker exec "${name}" systemctl is-system-running || true)"
	case "${state}" in
	running | degraded) break ;;
	esac
	sleep 2
done
event "systemd state: ${state}"

event "install Ansible and the collections of main"
docker exec -w /roles/ansible_mailserver "${name}" bash -euxc '
	dnf -y install python3.12 python3.12-pip tar bzip2 findutils git
	python3.12 -m pip install --upgrade pip ansible-core
	ansible-galaxy collection install -r collections/requirements.yml
	printf "%s\n" "---" "- hosts: all" "  roles:" "    - ansible_mailserver" \
		> /root/old_playbook.yml
'

event "deploy the 2.x role (up to 60 minutes)"
docker exec -e ANSIBLE_ROLES_PATH=/roles -e ANSIBLE_FORCE_COLOR=0 \
	-e "LEGO_CA_CERTIFICATES=${pebble_ca}" -e LEGO_CA_SERVER_NAME=pebble \
	"${name}" ansible-playbook -i localhost, -c local \
	-e ansible_python_interpreter=/usr/bin/python3.12 \
	-e @/root/old_vars.yml /root/old_playbook.yml
event "the 2.x role finished"

docker exec "${name}" systemctl is-active httpd mariadb
docker exec "${name}" bash /root/record_urls.sh before "${domain}"
rm -f "${ca_file}"
event "baseline done"
