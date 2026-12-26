#!/usr/bin/env bash
# Runs tests/vpn_routing.sh in an AlmaLinux 8 container, the operating system of
# the servers, so that the test uses the wireguard-tools and the iptables of
# the target and not those of the runner. Start it from the root of the
# repository in a privileged container (network namespaces, interfaces):
#   docker run --rm --privileged -v "$PWD:/repo:ro" -w /repo almalinux:8 \
#     bash tests/vpn_routing_container.sh
# The WireGuard and netfilter modules come from the kernel of the host.
set -eu -o pipefail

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

dnf_install epel-release
dnf_install wireguard-tools iproute iptables nftables iputils procps-ng gawk \
	strace util-linux python3.12 python3.12-pip qrencode git
python3.12 -m venv /opt/venv
/opt/venv/bin/pip install --quiet ansible-core
export PATH="/opt/venv/bin:${PATH}"
# The collections of the role, in a folder of their own (the repository is
# mounted read only), before any playbook runs
export ANSIBLE_COLLECTIONS_PATH=/opt/collections
bash collections/install.sh collections/requirements.yml
# The repository is mounted read only
export PYTHONDONTWRITEBYTECODE=1

echo "##### container: $(grep '^PRETTY_NAME=' /etc/os-release), kernel $(uname -r)"
rpm -q wireguard-tools iptables nftables qrencode
exec bash tests/vpn_routing.sh
