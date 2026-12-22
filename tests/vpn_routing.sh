#!/usr/bin/env bash
# Test of the VPN routing (todo/role.md, the item VPN routing, DNS and CIDRs).
# Needs root, the WireGuard kernel module, wireguard-tools, iproute2, iptables,
# ping, python3 and ansible-playbook. It renders the WireGuard files of the
# role (tests/vpn_routing.yml) and builds this network of namespaces:
#   vpnt-srv  the server, eth0 203.0.113.1, FORWARD and INPUT policy DROP
#   vpnt-ca   client a, eth0 203.0.113.11, lan0 192.168.77.2 (its own LAN)
#   vpnt-cb   client b, eth0 203.0.113.12
#   vpnt-net  an Internet host, 203.0.113.50
#   vpnt-lan  a host of the LAN of client a, 192.168.77.10
# Every check prints a line "##### vpn-routing: <name>: ok" or "...: FAILED".
# The exit code is not 0 when a check failed.
set -u -o pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
failures=0
srv=vpnt-srv
ca=vpnt-ca
cb=vpnt-cb
net=vpnt-net
lan=vpnt-lan
server_ip=203.0.113.1
internet_ip=203.0.113.50
lan_host=192.168.77.10
server_vpn4=10.42.42.1
server_vpn6=fd00::10:42:1
pids=()

nsx() {
	local ns="$1"
	shift
	ip netns exec "${ns}" "$@"
}

not() {
	! "$@"
}

check() {
	local name="$1"
	shift
	if "$@" >"${work}/check.out" 2>&1; then
		echo "##### vpn-routing: ${name}: ok"
	else
		echo "##### vpn-routing: ${name}: FAILED"
		sed 's/^/    /' "${work}/check.out"
		failures=$((failures + 1))
	fi
}

cleanup() {
	local pid ns
	for pid in "${pids[@]:-}"; do
		[ -n "${pid}" ] && kill "${pid}" 2>/dev/null
	done
	for ns in "${srv}" "${ca}" "${cb}" "${net}" "${lan}"; do
		ip netns del "${ns}" 2>/dev/null
	done
	ip link del vpnt-br 2>/dev/null
	rm -rf "${work}"
}
trap cleanup EXIT

ping_to() {
	local ns="$1" address="$2"
	if [[ "${address}" == *:* ]]; then
		nsx "${ns}" ping -6 -c 2 -W 3 -n "${address}"
	else
		nsx "${ns}" ping -4 -c 2 -W 3 -n "${address}"
	fi
}

route_dev() {
	nsx "$1" ip route get "$2" | grep -Eq " dev $3( |\$)"
}

ask_seen() {
	local ns="$1" address="$2" port="$3" expected="$4" answer
	answer="$(nsx "${ns}" python3 "${repo}/tests/vpn_udp_echo.py" ask "${address}" "${port}")" || return 1
	[ "${answer}" = "seen ${expected}" ] || {
		echo "answer: ${answer}, expected: seen ${expected}"
		return 1
	}
}

# The same for TCP: the port 443 of Apache, where a client of the VPN asks for DNS
# over HTTPS. The server sees the VPN address of the client, which Apache hands
# to DNSDist as the source of the query (the VPN pools are internal there).
ask_tcp_seen() {
	local ns="$1" address="$2" port="$3" expected="$4" answer
	answer="$(nsx "${ns}" python3 "${repo}/tests/vpn_tcp_echo.py" ask "${address}" "${port}")" || return 1
	[ "${answer}" = "seen ${expected}" ] || {
		echo "answer: ${answer}, expected: seen ${expected}"
		return 1
	}
}

filter_check() {
	PYTHONPATH="${repo}/filter_plugins" python3 - <<'PY'
import ipaddress
import sys

from vpn_routes import exclude_networks

result = exclude_networks(["0.0.0.0/0"], ["10.0.0.0/8", "203.0.113.1/32"])
nets = [ipaddress.ip_network(n) for n in result]
total = sum(n.num_addresses for n in nets)
cuts = [ipaddress.ip_network("10.0.0.0/8"), ipaddress.ip_network("203.0.113.1/32")]
bad = [str(n) for n in nets if any(n.overlaps(c) for c in cuts)]
if total != 2**32 - 2**24 - 1 or bad:
    print("total", total, "overlapping", bad)
    sys.exit(1)
PY
}

routes_check() {
	python3 - "$1" "${server_ip}" <<'PY'
import ipaddress
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
line = re.findall(r"^AllowedIPs = (.*)$", text, re.M)[-1]
nets = [ipaddress.ip_network(part.strip()) for part in line.split(",")]


def covered(address):
    ip = ipaddress.ip_address(address)
    return any(ip in net for net in nets if net.version == ip.version)


problems = []
for address in (sys.argv[2], "10.1.2.3", "172.20.0.1", "192.168.77.10"):
    if covered(address):
        problems.append(address + " is routed through the tunnel")
for address in ("10.42.42.1", "10.42.42.3", "fd00::10:42:1", "203.0.113.50", "8.8.8.8"):
    if not covered(address):
        problems.append(address + " is not routed through the tunnel")
print(len(nets), "prefixes")
if problems:
    print("\n".join(problems))
    sys.exit(1)
PY
}

no_rules_left() {
	! {
		nsx "${srv}" iptables -S
		nsx "${srv}" ip6tables -S
		nsx "${srv}" iptables -t nat -S
	} |
		grep -q -e wg0 -e 10.42.42.0/24 -e 25472
}

setup_network() {
	local ns
	for ns in "${srv}" "${ca}" "${cb}" "${net}" "${lan}"; do
		ip netns del "${ns}" 2>/dev/null
		ip netns add "${ns}" || return 1
		nsx "${ns}" ip link set lo up
	done
	ip link del vpnt-br 2>/dev/null
	ip link add vpnt-br type bridge || return 1
	ip link set vpnt-br up
	local pair="${srv}:203.0.113.1 ${ca}:203.0.113.11 ${cb}:203.0.113.12 ${net}:203.0.113.50"
	local item name address host
	for item in ${pair}; do
		name="${item%%:*}"
		address="${item#*:}"
		host="vpnt-h-${name#vpnt-}"
		ip link add "${host}" type veth peer name eth0 netns "${name}" || return 1
		ip link set "${host}" master vpnt-br
		ip link set "${host}" up
		nsx "${name}" ip addr add "${address}/24" dev eth0
		nsx "${name}" ip link set eth0 up
	done
	ip link add lan0 netns "${ca}" type veth peer name eth0 netns "${lan}" || return 1
	nsx "${ca}" ip addr add 192.168.77.2/24 dev lan0
	nsx "${ca}" ip link set lan0 up
	nsx "${lan}" ip addr add "${lan_host}/24" dev eth0
	nsx "${lan}" ip link set eth0 up
	nsx "${srv}" sysctl -qw net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1
	nsx "${srv}" iptables -P INPUT DROP
	nsx "${srv}" iptables -P FORWARD DROP
	nsx "${srv}" ip6tables -P INPUT DROP
	nsx "${srv}" ip6tables -P FORWARD DROP
}

render_files() {
	local server_key server_pub a_key a_pub b_key b_pub psk_a psk_b
	server_key="$(wg genkey)"
	server_pub="$(wg pubkey <<<"${server_key}")"
	a_key="$(wg genkey)"
	a_pub="$(wg pubkey <<<"${a_key}")"
	b_key="$(wg genkey)"
	b_pub="$(wg pubkey <<<"${b_key}")"
	psk_a="$(wg genpsk)"
	psk_b="$(wg genpsk)"
	cat >"${work}/keys.json" <<EOF
{"vpn_test_dir": "${work}", "wg_configs": {
 "server": {"privatekey": "${server_key}", "publickey": "${server_pub}", "psk": "", "owner": "root", "cidr": "10.42.42.1, fd00::10:42:1"},
 "ca": {"privatekey": "${a_key}", "publickey": "${a_pub}", "psk": "${psk_a}", "owner": "alice", "cidr": "10.42.42.2, fd00::10:42:2"},
 "cb": {"privatekey": "${b_key}", "publickey": "${b_pub}", "psk": "${psk_b}", "owner": "bob", "cidr": "10.42.42.3, fd00::10:42:3"}}}
EOF
	ANSIBLE_FILTER_PLUGINS="${repo}/filter_plugins" ANSIBLE_LOCALHOST_WARNING=False \
		ansible-playbook -i localhost, -c local "${repo}/tests/vpn_routing.yml" \
		-e "@${work}/keys.json" || return 1
	mkdir -p "${work}/srv-run" "${work}/ca-run" "${work}/cb-run"
	# the scripts are called by their path in the work directory, and the DNS
	# and the endpoint name cannot be used by wg-quick in a namespace
	sed "s#/etc/wireguard/helper/#${work}/helper/#" "${work}/srv/wg0.conf" \
		>"${work}/srv-run/wg0.conf"
	local client
	for client in ca cb; do
		sed -e '/^DNS = /d' -e "s#vpn.example.test#${server_ip}#" \
			"${work}/${client}/wg0.conf" >"${work}/${client}-run/wg0.conf"
	done
	chmod 600 "${work}"/*-run/wg0.conf
}

# Shows who opens the config of the server and with which rights; the CI log
# of a failed wg-quick start said Permission denied without a cause
diagnose_access() {
	local label="$1"
	shift
	echo "===== access to the config of the server as ${label} ====="
	"$@" id
	"$@" grep '^Cap' /proc/self/status
	"$@" cat /proc/self/attr/current || true
	"$@" head -c 0 "${work}/srv-run/wg0.conf" && echo "can open the config"
}

# Starts the server again to see which call is refused: the installed lines of
# wg-quick, the file system and security settings, the kernel log, a trace of
# the shell and the system calls on the file. The tunnel is taken down again if
# it comes up.
diagnose_start() {
	local conf="${work}/srv-run/wg0.conf" quick
	quick="$(command -v wg-quick)"
	echo "===== wg-quick: package and lines 35 to 45 ====="
	{ rpm -q wireguard-tools || dpkg -s wireguard-tools | grep -E '^Version'; } 2>&1
	sed -n '35,45p' "${quick}"
	echo "===== file system and security settings ====="
	findmnt -T "${work}"
	cat /sys/kernel/security/lsm
	echo
	sysctl fs.protected_regular fs.protected_hardlinks
	echo "===== denials in the kernel log ====="
	dmesg 2>&1 | grep -iE 'apparmor|denied|audit' | tail -n 10 || true
	echo "===== the start of the server with bash -x ====="
	nsx "${srv}" bash -x "${quick}" up "${conf}" 2>&1 | tail -n 40 || true
	nsx "${srv}" wg-quick down "${conf}" >/dev/null 2>&1 || true
	echo "===== the start of the server with strace ====="
	if command -v strace >/dev/null; then
		nsx "${srv}" strace -f -qq -e trace=file,execve \
			-o "${work}/strace.log" "${quick}" up "${conf}" 2>&1 | tail -n 5 || true
		grep -E 'EACCES|EPERM|wg0.conf|execve' "${work}/strace.log" | tail -n 40 || true
		nsx "${srv}" wg-quick down "${conf}" >/dev/null 2>&1 || true
	else
		echo "strace is not installed"
	fi
}

diagnose() {
	local ns
	echo "===== permissions of the work directory and the configs ====="
	namei -l "${work}/srv-run/wg0.conf"
	ls -l "${work}"/*-run/wg0.conf
	diagnose_access "root of the runner"
	diagnose_access "root in ${srv}" nsx "${srv}"
	diagnose_start
	for ns in "${srv}" "${ca}" "${cb}"; do
		echo "===== ${ns}: addresses, routes, rules, wg ====="
		nsx "${ns}" ip -br addr
		nsx "${ns}" ip route
		nsx "${ns}" ip rule
		nsx "${ns}" wg show
	done
	echo "===== ${srv}: firewall ====="
	nsx "${srv}" iptables -S
	nsx "${srv}" ip6tables -S
	nsx "${srv}" iptables -t nat -S
}

# The real QR code task of the role with the real qrencode of the container
qr_check() {
	ANSIBLE_LOCALHOST_WARNING=False \
		ansible-playbook -i localhost, -c local "${repo}/tests/vpn_routing_qr.yml" \
		-e "vpn_test_dir=${work}" || return 1
	# the first eight bytes of every PNG file
	[ "$(head -c 8 "${work}/ca/wg0.png" | od -An -tx1 | tr -d ' \n')" = 89504e470d0a1a0a ] || {
		echo "wg0.png is no PNG file"
		return 1
	}
}

check "the route filter leaves out exactly the excluded ranges" filter_check

check "the network of namespaces is built" setup_network
check "the files of the role are rendered" render_files
check "client a: the routes of the config" routes_check "${work}/ca/wg0.conf"
check "client b: the routes of the config" routes_check "${work}/cb/wg0.conf"
check "client a: the DNS server of the config is the server" \
	grep -qx "DNS = ${server_vpn4}, ${server_vpn6}" "${work}/ca/wg0.conf"
check "client a: the QR code is generated with the real qrencode" qr_check

nsx "${net}" python3 "${repo}/tests/vpn_udp_echo.py" serve "${internet_ip}" 7 &
pids+=("$!")
check "the server starts its tunnel and the routing script" \
	nsx "${srv}" wg-quick up "${work}/srv-run/wg0.conf"
nsx "${srv}" python3 "${repo}/tests/vpn_udp_echo.py" serve "${server_vpn4}" 53 &
pids+=("$!")
nsx "${srv}" python3 "${repo}/tests/vpn_udp_echo.py" serve "${server_vpn6}" 53 &
pids+=("$!")
nsx "${srv}" python3 "${repo}/tests/vpn_tcp_echo.py" serve "${server_vpn4}" 443 &
pids+=("$!")
nsx "${srv}" python3 "${repo}/tests/vpn_tcp_echo.py" serve "${server_vpn6}" 443 &
pids+=("$!")
check "client a starts its tunnel" nsx "${ca}" wg-quick up "${work}/ca-run/wg0.conf"
check "client b starts its tunnel" nsx "${cb}" wg-quick up "${work}/cb-run/wg0.conf"

check "the endpoint is not routed through the tunnel" route_dev "${ca}" "${server_ip}" eth0
check "the LAN of client a stays on its own interface" route_dev "${ca}" "${lan_host}" lan0
check "client a reaches its LAN host" ping_to "${ca}" "${lan_host}"

for client in "${ca}" "${cb}"; do
	check "${client} reaches the server (IPv4)" ping_to "${client}" "${server_vpn4}"
	check "${client} reaches the server (IPv6)" ping_to "${client}" "${server_vpn6}"
	check "${client} reaches port 53 of the server (IPv4)" ask_seen "${client}" "${server_vpn4}" 53 "$([ "${client}" = "${ca}" ] && echo 10.42.42.2 || echo 10.42.42.3)"
	check "${client} reaches port 53 of the server (IPv6)" ask_seen "${client}" "${server_vpn6}" 53 "$([ "${client}" = "${ca}" ] && echo fd00::10:42:2 || echo fd00::10:42:3)"
	client_vpn4="$([ "${client}" = "${ca}" ] && echo 10.42.42.2 || echo 10.42.42.3)"
	client_vpn6="$([ "${client}" = "${ca}" ] && echo fd00::10:42:2 || echo fd00::10:42:3)"
	check "${client} reaches port 443 of the server, DNS over HTTPS (IPv4), as its VPN address" ask_tcp_seen "${client}" "${server_vpn4}" 443 "${client_vpn4}"
	check "${client} reaches port 443 of the server, DNS over HTTPS (IPv6), as its VPN address" ask_tcp_seen "${client}" "${server_vpn6}" 443 "${client_vpn6}"
	check "${client} reaches an Internet host through the server (NAT)" ask_seen "${client}" "${internet_ip}" 7 "${server_ip}"
done

check "client a reaches client b (IPv4)" ping_to "${ca}" 10.42.42.3
check "client a reaches client b (IPv6)" ping_to "${ca}" fd00::10:42:3
check "client b reaches client a (IPv4)" ping_to "${cb}" 10.42.42.2
check "client b reaches client a (IPv6)" ping_to "${cb}" fd00::10:42:2
check "the handshake of both clients is done" bash -c \
	"ip netns exec ${srv} wg show wg0 latest-handshakes | awk '{ if (\$2 > 0) n++ } END { exit n == 2 ? 0 : 1 }'"

# Control: the test must be able to fail. Without the rule that accepts
# traffic from wg0 to wg0 the clients must not reach each other.
nsx "${srv}" iptables -D FORWARD -i wg0 -o wg0 -j ACCEPT
nsx "${srv}" ip6tables -D FORWARD -i wg0 -o wg0 -j ACCEPT
check "control: without the wg0 to wg0 rule client a does not reach client b" \
	not ping_to "${ca}" 10.42.42.3
nsx "${srv}" iptables -I FORWARD 1 -i wg0 -o wg0 -j ACCEPT
nsx "${srv}" ip6tables -I FORWARD 1 -i wg0 -o wg0 -j ACCEPT
check "control: with the rule back client a reaches client b" ping_to "${ca}" 10.42.42.3

check "the server stops its tunnel and the remove script" \
	nsx "${srv}" wg-quick down "${work}/srv-run/wg0.conf"
check "the remove script leaves no rule of the VPN" no_rules_left

if [ "${failures}" -ne 0 ]; then
	diagnose
fi
echo "##### vpn-routing: ${failures} checks failed"
[ "${failures}" -eq 0 ]
