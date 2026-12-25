#!/usr/bin/env bash
# Probes TCP port 443 from the sources of the views test
# (tests/container_deploy.sh) in an AlmaLinux 8 container. It takes about a
# minute and does not deploy the role: a listener of Python answers on the
# address of the container, and curl connects to it from the default source,
# from the LAN source and from the outside source, which are addresses added to
# the loopback, as in the views test. Port 53 and port 8443 are probed the same
# way, so that a rule that only drops 443 can be told from a kernel or network
# path that drops everything from these sources. Start it from the root of the
# repository in a privileged container:
#   docker run --rm --privileged -v "$PWD:/repo:ro" -w /repo \
#     ghcr.io/almalinux/almalinux:8 bash tests/lan_source_443_container.sh
# A line "##### lan-source: FAILED ..." is a failed probe
# (tests/ci_log_to_json.py).
set -eu -o pipefail

lan_source=10.99.0.7
outside_source=198.51.100.7
ports=(443 53 8443)
failed=0

dnf_install() {
	local attempt
	for attempt in 1 2 3; do
		if timeout 240 dnf -y install "$@"; then
			return 0
		fi
		echo "dnf install failed, attempt ${attempt}"
	done
	return 1
}

dnf_install iproute python3 procps-ng nftables iptables

echo "##### container: $(grep '^PRETTY_NAME=' /etc/os-release), kernel $(uname -r)"
host_ip="$(ip -4 route get 1.1.1.1 | sed -n 's/.* src \([0-9.]*\).*/\1/p')"
echo "##### address of the container: ${host_ip}"
ip addr add "${lan_source}/32" dev lo
ip addr add "${outside_source}/32" dev lo

echo 'route to the address of the container from each source'
ip route get "${host_ip}"
ip route get "${host_ip}" from "${lan_source}" iif lo || true
ip route get "${host_ip}" from "${outside_source}" iif lo || true
echo "kernel rp_filter all/lo/default, accept_local all/lo, route_localnet: $(sysctl -n net.ipv4.conf.all.rp_filter net.ipv4.conf.lo.rp_filter net.ipv4.conf.default.rp_filter net.ipv4.conf.all.accept_local net.ipv4.conf.lo.accept_local net.ipv4.conf.all.route_localnet 2>&1 | tr '\n' ' ')"
echo 'ip rule and the local table'
ip rule show
ip route show table local
echo 'firewall rules inside the container'
nft list ruleset 2>&1 | head -n 40 || true
iptables -S 2>&1 | head -n 30 || true

for port in "${ports[@]}"; do
	(cd /tmp && exec python3 -m http.server "${port}" >/dev/null 2>&1) &
done
sleep 2
ss -ltn

probe() {
	local source="$1" port="$2" out
	local args=()
	if [ "${source}" != default ]; then
		args=(--interface "${source}")
	fi
	if out="$(curl -sS -o /dev/null --connect-timeout 5 --max-time 8 \
		-w 'http=%{http_code} ct=%{time_connect}' \
		${args[@]+"${args[@]}"} "http://${host_ip}:${port}/" 2>&1)"; then
		echo "##### lan-source: ok ${source} to ${host_ip}:${port} ${out}"
	else
		echo "##### lan-source: FAILED ${source} to ${host_ip}:${port} ${out}"
		failed=1
	fi
}

for port in "${ports[@]}"; do
	for source in default "${lan_source}" "${outside_source}"; do
		probe "${source}" "${port}"
	done
done

if [ "${failed}" -ne 0 ]; then
	echo '##### lan-source: FAILED at least one probe did not connect'
	exit 1
fi
echo '##### lan-source: all probes connected'
