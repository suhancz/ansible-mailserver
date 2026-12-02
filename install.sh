#!/bin/bash
# Installs the mail server on this machine with the Ansible role: on a server
# (bare metal or virtual machine) and in the container of the Dockerfile, with
# the same input. See docs/install.md and docs/container.md.
#
# Run it as root on AlmaLinux 8, from a checkout of the role:
#   sudo ./install.sh --config /etc/mailserver
set -euo pipefail
umask 077

usage() {
	cat <<'EOF'
Usage: install.sh [options]

Installs the mail server with the Ansible role on this machine (as root).

Input, the same as for ansible-playbook with the role:
  --config DIR        directory with the variable files (*.yml, *.yaml, *.json;
                      Ansible Vault files work with DIR/vault-password);
                      default /etc/mailserver, in a container /config
  -e, --extra-vars V  extra vars: a JSON or YAML mapping, or @file; can be
                      repeated; they win over the files. The environment
                      variable MAILSERVER_EXTRA_VARS is the same as one -e and
                      does not show in the process list. key=value is refused,
                      because it would show on a command line.
  --secrets-file F    variable file that is loaded before DIR (generated
                      passwords of the container)

Options:
  --container         the target is a container: sets mailserver_container
  --skip-tooling      do not install Python, Ansible and the collections
  --tooling-only      install only the tooling and exit (image build)
  --repo URL          clone the role from URL when this script is not in a
                      checkout of it
  --ref REF           branch or tag to clone
  --remove-config     delete the variable files of DIR after a successful run
  -h, --help          show this text
EOF
}

die() {
	echo "install.sh: $*" >&2
	exit 1
}

config_dir=""
container=false
skip_tooling=false
tooling_only=false
remove_config=false
repo='https://github.com/suhancz/ansible-mailserver.git'
ref=""
secrets_file=""
extra=()
if [ -n "${MAILSERVER_EXTRA_VARS:-}" ]; then
	extra+=("${MAILSERVER_EXTRA_VARS}")
fi

while [ "$#" -gt 0 ]; do
	case "$1" in
	--config)
		config_dir="${2:?--config needs a directory}"
		shift 2
		;;
	-e | --extra-vars)
		extra+=("${2:?$1 needs a value}")
		shift 2
		;;
	--secrets-file)
		secrets_file="${2:?--secrets-file needs a file}"
		shift 2
		;;
	--repo)
		repo="${2:?--repo needs a URL}"
		shift 2
		;;
	--ref)
		ref="${2:?--ref needs a branch or tag}"
		shift 2
		;;
	--container)
		container=true
		shift
		;;
	--skip-tooling)
		skip_tooling=true
		shift
		;;
	--tooling-only)
		tooling_only=true
		shift
		;;
	--remove-config)
		remove_config=true
		shift
		;;
	-h | --help)
		usage
		exit 0
		;;
	*)
		usage >&2
		die "unknown option: $1"
		;;
	esac
done

[ "$(id -u)" -eq 0 ] || die 'run it as root'

if [ -r /etc/os-release ]; then
	# shellcheck disable=SC1091
	. /etc/os-release
	if [ "${ID:-}" != almalinux ] || [ "${VERSION_ID%%.*}" != 8 ]; then
		echo "install.sh: warning: made for AlmaLinux 8, this is ${PRETTY_NAME:-unknown}" >&2
	fi
fi

script_dir="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")")" && pwd)"
export PATH="/usr/local/bin:${PATH}"

install_tooling() {
	dnf -y install python3.12 python3.12-pip git tar bzip2 findutils
	python3.12 -m pip install --no-cache-dir --upgrade ansible-core Unidecode
}

install_collections() {
	ansible-galaxy collection install -r "$1" -p /usr/share/ansible/collections
}

if [ "${tooling_only}" = true ]; then
	install_tooling
	install_collections "${script_dir}/collections/requirements.yml"
	dnf clean all
	exit 0
fi

work="$(mktemp -d /run/mailserver-install.XXXXXX)"
trap 'rm -rf "${work}"' EXIT

if [ "${skip_tooling}" != true ]; then
	install_tooling
fi

# The role: the checkout this script is in, or a clone of the repository
if [ -f "${script_dir}/install.sh" ] && [ -f "${script_dir}/tasks/main.yml" ]; then
	role_src="${script_dir}"
else
	git clone --depth 1 ${ref:+--branch "${ref}"} "${repo}" "${work}/role"
	role_src="${work}/role"
fi
mkdir "${work}/roles"
ln -s "${role_src}" "${work}/roles/ansible_mailserver"

if [ "${skip_tooling}" != true ]; then
	install_collections "${role_src}/collections/requirements.yml"
fi

# The input
if [ -z "${config_dir}" ]; then
	if [ "${container}" = true ]; then
		config_dir=/config
	else
		config_dir=/etc/mailserver
	fi
fi
has_files=false
if [ -d "${config_dir}" ] && [ -n "$(find "${config_dir}" -maxdepth 1 -type f \
	\( -name '*.yml' -o -name '*.yaml' -o -name '*.json' \) -print -quit)" ]; then
	has_files=true
fi
if [ "${has_files}" = false ] && [ "${#extra[@]}" -eq 0 ]; then
	die "no variables: put *.yml, *.yaml or *.json files in ${config_dir} or give extra vars with -e"
fi
if [ -n "${secrets_file}" ] && [ ! -f "${secrets_file}" ]; then
	die "${secrets_file} does not exist"
fi

args=()
if [ -f "${config_dir}/vault-password" ]; then
	args+=(--vault-password-file "${config_dir}/vault-password")
fi

# Extra vars reach Ansible as files in a private directory, never as text on a
# command line, which other users can read in /proc
index=0
for value in "${extra[@]}"; do
	if [[ "${value}" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; then
		die 'extra vars as key=value would show on a command line: give a JSON or YAML mapping, or @file'
	fi
	if [ "${value:0:1}" = '@' ]; then
		args+=(-e "${value}")
	else
		index=$((index + 1))
		printf '%s' "${value}" >"${work}/extra-${index}.yml"
		args+=(-e "@${work}/extra-${index}.yml")
	fi
done

export ANSIBLE_ROLES_PATH="${work}/roles"
export ANSIBLE_LOCALHOST_WARNING=False
export ANSIBLE_INVENTORY_UNPARSED_WARNING=False

# What belongs to the install itself is set after your input, so it wins.
# Modern ansible-core runs modules on Python 3.12; its DNF helper can use the
# older system interpreter for the distribution's DNF bindings.
args+=(
	-e ansible_python_interpreter=/usr/bin/python3.12
	-e "mailserver_install_config_dir=${config_dir}"
	-e "mailserver_install_has_files=${has_files}"
)
if [ -n "${secrets_file}" ]; then
	args+=(-e "mailserver_install_secrets_file=${secrets_file}")
fi
if [ "${container}" = true ]; then
	args+=(-e '{"mailserver_container": true}')
fi

ansible-playbook -i localhost, -c local "${args[@]}" \
	"${role_src}/install/playbook.yml"

if [ "${remove_config}" = true ] && [ -d "${config_dir}" ]; then
	echo "Removing the variable files of ${config_dir}"
	find "${config_dir}" -maxdepth 1 -type f \
		\( -name '*.yml' -o -name '*.yaml' -o -name '*.json' \
		-o -name vault-password \) -print -delete
fi
