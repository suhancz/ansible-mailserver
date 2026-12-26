#!/bin/bash
# Installs the mail server on a machine with the Ansible role: on the machine
# itself (a server, bare metal or virtual machine, or the container of the
# Dockerfile) or, with --host, on another machine over ssh. The input is the
# same in every case. See docs/install.md and docs/container.md.
#
# The part that runs on your own machine in the remote mode is written for
# Bash 3.2 (the one of macOS) and for the tools of both Linux and macOS: no
# readlink -f, no find -quit, no empty array under set -u.
#
# On the server itself, as root on AlmaLinux 8, from a checkout of the role:
#   sudo ./install.sh --config /etc/mailserver
# From your own machine, over ssh:
#   ./install.sh --host server.example.org --config ~/mailserver-config
set -euo pipefail
umask 077

usage() {
	cat <<'EOF'
Usage: install.sh [options]

Installs the mail server with the Ansible role. Without --host it installs on
this machine (as root). With --host it installs on another machine over ssh.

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

Remote mode (run it on your own machine, Linux or macOS, not on the server):
  --host HOST         install on HOST over ssh; Ansible, the variable files and
                      the extra vars stay on this machine
  --user USER         ssh user (default root)
  --port PORT         ssh port (default 22)
  --key FILE          ssh private key (default: the ssh agent and ~/.ssh)
  --become            the user is not root: use sudo without a password

Options:
  --python PATH       Python interpreter of the target for the modules
                      (default /usr/bin/python3.12)
  --container         the target is a container: sets mailserver_container
  --skip-tooling      do not install Python, Ansible and the collections (on
                      the target in remote mode: only Python and its packages)
  --tooling-only      install only the tooling and exit (image build)
  --packages-only     install the repositories and the packages of the role
                      (the DNF lists of files/dnf, the Python lists of
                      files/python) with the package tasks of the role and
                      exit; no input, nothing is configured (image build, after
                      the tooling, with --skip-tooling)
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
packages_only=false
remove_config=false
remote=false
host=""
user=root
port=22
key=""
become=false
python=/usr/bin/python3.12
repo='https://github.com/suhancz/ansible-mailserver.git'
ref=""
secrets_file=""
# Bash 3.2 treats an empty array as unset under set -u: every expansion of
# extra has the ${extra[@]+...} form
extra=()
have_extra=false
if [ -n "${MAILSERVER_EXTRA_VARS:-}" ]; then
	extra+=("${MAILSERVER_EXTRA_VARS}")
	have_extra=true
fi

while [ "$#" -gt 0 ]; do
	case "$1" in
	--config)
		config_dir="${2:?--config needs a directory}"
		shift 2
		;;
	-e | --extra-vars)
		extra+=("${2:?$1 needs a value}")
		have_extra=true
		shift 2
		;;
	--secrets-file)
		secrets_file="${2:?--secrets-file needs a file}"
		shift 2
		;;
	--host)
		host="${2:?--host needs a host name or address}"
		shift 2
		;;
	--user)
		user="${2:?--user needs a user name}"
		shift 2
		;;
	--port)
		port="${2:?--port needs a port number}"
		shift 2
		;;
	--key)
		key="${2:?--key needs a file}"
		shift 2
		;;
	--become)
		become=true
		shift
		;;
	--python)
		python="${2:?--python needs a path}"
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
	--packages-only)
		packages_only=true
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

if [ -n "${host}" ]; then
	remote=true
fi

export PATH="/usr/local/bin:${PATH}"

if [ "${remote}" = true ]; then
	[ "${tooling_only}" = false ] || die '--tooling-only is for this machine, not for --host'
	[ "${packages_only}" = false ] || die '--packages-only is for this machine, not for --host'
	[[ "${host}" =~ ^[A-Za-z0-9._:-]+$ ]] || die "bad --host: ${host}"
	[[ "${user}" =~ ^[A-Za-z0-9._-]+$ ]] || die "bad --user: ${user}"
	[[ "${port}" =~ ^[0-9]+$ ]] || die "bad --port: ${port}"
	if [ -n "${key}" ]; then
		[ -f "${key}" ] || die "${key} does not exist"
		[[ "${key}" != *[[:space:]]* ]] || die 'the path of --key must not contain spaces'
	fi
	command -v ansible-playbook >/dev/null ||
		die 'ansible-playbook not found: install ansible-core on this machine first'
	if [ "${skip_tooling}" != true ]; then
		command -v ansible-galaxy >/dev/null ||
			die 'ansible-galaxy not found: install ansible-core on this machine first'
		command -v ssh >/dev/null || die 'ssh not found'
	fi
else
	[ "$(id -u)" -eq 0 ] || die 'run it as root'
	if [ -r /etc/os-release ]; then
		# shellcheck disable=SC1091
		. /etc/os-release
		if [ "${ID:-}" != almalinux ] || [ "${VERSION_ID%%.*}" != 8 ]; then
			echo "install.sh: warning: made for AlmaLinux 8, this is ${PRETTY_NAME:-unknown}" >&2
		fi
	fi
fi

# The directory of this script with the links resolved; readlink -f is not on
# every macOS, plain readlink is on both
resolve_script_dir() {
	local path="$1" dir
	while [ -h "${path}" ]; do
		dir="$(cd "$(dirname "${path}")" && pwd -P)"
		path="$(readlink "${path}")"
		case "${path}" in
		/*) ;;
		*) path="${dir}/${path}" ;;
		esac
	done
	(cd "$(dirname "${path}")" && pwd -P)
}
script_dir="$(resolve_script_dir "${BASH_SOURCE[0]:-$0}")"

# The packages of the machine that runs Ansible are in the role, in the lists
# that tasks/os installs on the target as well: DNF packages in
# files/dnf/controller.txt and Python packages in
# files/python/requirements-controller.txt. The entries of a list are the
# lines that start with a letter or a digit (the others are comments).
list_entries() {
	[ -f "$1" ] || die "$1 does not exist"
	grep -E '^[A-Za-z0-9]' "$1"
}

# The directory of the role is the argument; it has the lists
install_tooling() {
	list_entries "$1/files/dnf/controller.txt" | xargs dnf -y install
	python3.12 -m pip install --no-cache-dir --upgrade \
		-r "$1/files/python/requirements-controller.txt"
}

install_collections() {
	# Galaxy answers 503 now and then, so the download is tried three times;
	# then the repositories of requirements-git.yml (the tags of what Galaxy
	# installed last, written by the workflow collections-pin.yml) are tried
	local attempt git_requirements
	git_requirements="$(dirname "$1")/requirements-git.yml"
	for attempt in 1 2 3; do
		ansible-galaxy collection install --upgrade -r "$1" -p "$2" &&
			return 0
		[[ ${attempt} -lt 3 ]] && sleep 20
	done
	grep -q 'type: git' "${git_requirements}" 2>/dev/null || return 1
	echo "Galaxy did not answer: the collections come from ${git_requirements}" >&2
	# --no-deps: the dependencies are in that file too, and Galaxy is not asked
	ansible-galaxy collection install --upgrade --no-deps \
		-r "${git_requirements}" -p "$2"
}

# Remote mode: the target gets the same packages as the machine that runs
# Ansible. The names of the DNF packages are checked before they become part
# of the text that runs on the target; the Python requirements go over the
# connection as input of pip.
bootstrap_target() {
	local sudo_cmd=""
	local ssh_args=(-p "${port}" -o BatchMode=yes)
	local packages
	local valid='^[A-Za-z0-9._+ -]+$'
	if [ -n "${key}" ]; then
		ssh_args+=(-i "${key}")
	fi
	if [ "${become}" = true ]; then
		sudo_cmd='sudo -n '
	fi
	packages="$(list_entries "$1/files/dnf/controller.txt" | tr '\n' ' ')"
	[[ "${packages}" =~ ${valid} ]] || die 'bad entry in files/dnf/controller.txt'
	# The command is put together on this machine on purpose: sudo_cmd and
	# packages are known here and are part of the text that runs on the target
	# shellcheck disable=SC2029
	ssh "${ssh_args[@]}" "${user}@${host}" "${sudo_cmd}dnf -y install ${packages}"
	# Same on purpose: sudo_cmd is expanded here and sent to the target
	# shellcheck disable=SC2029
	list_entries "$1/files/python/requirements-controller.txt" |
		ssh "${ssh_args[@]}" "${user}@${host}" \
			"${sudo_cmd}python3.12 -m pip install --no-cache-dir --upgrade -r /dev/stdin"
}

if [ "${tooling_only}" = true ]; then
	install_tooling "${script_dir}"
	install_collections "${script_dir}/collections/requirements.yml" \
		/usr/share/ansible/collections
	dnf clean all
	exit 0
fi

if [ "${remote}" = true ]; then
	work_base="${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}"
else
	work_base=/run
fi
work="$(mktemp -d "${work_base}/mailserver-install.XXXXXX")"
trap 'rm -rf "${work}"' EXIT

# The role: the checkout this script is in, or a clone of the repository. It
# comes first, because the lists of the packages are in it; on the server
# itself git is installed here when the clone needs it.
if [ -f "${script_dir}/install.sh" ] && [ -f "${script_dir}/tasks/main.yml" ]; then
	role_src="${script_dir}"
else
	if [ "${remote}" != true ]; then
		command -v git >/dev/null || dnf -y install git
	fi
	command -v git >/dev/null || die 'git not found: needed to clone the role'
	git clone --depth 1 ${ref:+--branch "${ref}"} "${repo}" "${work}/role"
	role_src="${work}/role"
fi
mkdir "${work}/roles"
ln -s "${role_src}" "${work}/roles/ansible_mailserver"

if [ "${skip_tooling}" != true ]; then
	if [ "${remote}" = true ]; then
		bootstrap_target "${role_src}"
		# Private to this run: the collections of this machine stay as they are
		install_collections "${role_src}/collections/requirements.yml" \
			"${work}/collections"
		export ANSIBLE_COLLECTIONS_PATH="${work}/collections"
	else
		install_tooling "${role_src}"
		install_collections "${role_src}/collections/requirements.yml" \
			/usr/share/ansible/collections
		# A machine that ran an older role has older collections in
		# ~/.ansible/collections, which Ansible reads first; the ones just
		# installed must win (the upgrade test of the Kolab branch stopped at
		# community.general.dnf_config_manager)
		export ANSIBLE_COLLECTIONS_PATH="/usr/share/ansible/collections:${ANSIBLE_COLLECTIONS_PATH:-${HOME}/.ansible/collections}"
	fi
fi

# Image build: the repositories and the packages of the role, installed by the
# package tasks that a server runs (tasks/packages.yml, with the lists of
# files/dnf and files/python), so that the first start of the container finds
# them in place. There is no input, and nothing is configured or started.
if [ "${packages_only}" = true ]; then
	export ANSIBLE_ROLES_PATH="${work}/roles"
	export ANSIBLE_LOCALHOST_WARNING=False
	export ANSIBLE_INVENTORY_UNPARSED_WARNING=False
	packages_args=(-e "ansible_python_interpreter=${python}")
	if [ "${container}" = true ]; then
		packages_args+=(-e '{"mailserver_container": true}')
	fi
	# The playbook is written here and not kept as a file of the repository: a
	# playbook next to the role makes ansible-lint look for the role in the
	# folder of the playbook
	cat >"${work}/packages.yml" <<'PLAYBOOK'
---
# The packages of the role without the configuration (install.sh
# --packages-only): the package tasks that a server runs, so that the
# repositories, the DNF packages of files/dnf and the Python packages of
# files/python are installed where the role puts them. No service is
# configured or started.
- name: Install the repositories and the packages of the role
  hosts: all
  gather_facts: true
  vars:
    mailserver_package_state: latest
  tasks:
    - name: Run the package tasks of the role
      ansible.builtin.include_role:
        name: ansible_mailserver
        tasks_from: packages.yml
PLAYBOOK
	ansible-playbook -i "localhost," -c local "${packages_args[@]}" \
		"${work}/packages.yml"
	dnf clean all
	exit 0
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
for file in "${config_dir}"/*.yml "${config_dir}"/*.yaml "${config_dir}"/*.json; do
	if [ -f "${file}" ]; then
		has_files=true
		break
	fi
done
if [ "${has_files}" = false ] && [ "${have_extra}" = false ]; then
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
for value in ${extra[@]+"${extra[@]}"}; do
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

# Ansible on macOS can stop with "a worker was found in a dead state" after a
# fork; this variable is the workaround of the Ansible FAQ
if [ "$(uname -s)" = Darwin ]; then
	export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
fi

# What belongs to the install itself is set after your input, so it wins.
# Modern ansible-core runs modules on Python 3.12; its DNF helper can use the
# older system interpreter for the distribution's DNF bindings.
args+=(
	-e "ansible_python_interpreter=${python}"
	-e "mailserver_install_config_dir=${config_dir}"
	-e "mailserver_install_has_files=${has_files}"
)
if [ -n "${secrets_file}" ]; then
	args+=(-e "mailserver_install_secrets_file=${secrets_file}")
fi
if [ "${container}" = true ]; then
	args+=(-e '{"mailserver_container": true}')
fi

# The variable files are read on this machine (include_vars), the role and its
# templates come from here too, and the tasks run on the target
if [ "${remote}" = true ]; then
	printf '[servers]\ntarget ansible_host=%s ansible_port=%s ansible_user=%s%s\n' \
		"${host}" "${port}" "${user}" \
		"${key:+ ansible_ssh_private_key_file=${key}}" \
		>"${work}/inventory.ini"
	run_args=(-i "${work}/inventory.ini")
	if [ "${become}" = true ]; then
		run_args+=(--become)
	fi
else
	# The comma makes Ansible read the text as a list of hosts, not as a file
	run_args=(-i "localhost," -c local)
fi

# The playbook is written here and not kept as a file of the repository: a
# playbook next to the role makes ansible-lint look for the role in the folder
# of the playbook. The variables come from every *.yml, *.yaml and *.json file
# in mailserver_install_config_dir (Ansible Vault files work too), after the
# optional file of generated passwords, so a value that the administrator sets
# wins. They are read on the machine that runs Ansible, not on the target. The
# two pre_tasks have tags: always, so that they also run when only some tags of
# the role run.
cat >"${work}/playbook.yml" <<'PLAYBOOK'
---
- name: Install the mail server with the role
  hosts: all
  gather_facts: true
  pre_tasks:
    - name: Load the file of generated passwords
      ansible.builtin.include_vars:
        file: "{{ mailserver_install_secrets_file }}"
      when: mailserver_install_secrets_file is defined
      no_log: true
      tags: always
    - name: Load the variable files of the administrator
      ansible.builtin.include_vars:
        dir: "{{ mailserver_install_config_dir }}"
        depth: 1
        extensions:
          - yml
          - yaml
          - json
      when: mailserver_install_has_files | bool
      no_log: true
      tags: always
  roles:
    - ansible_mailserver
PLAYBOOK

ansible-playbook "${run_args[@]}" "${args[@]}" \
	"${work}/playbook.yml"

if [ "${remove_config}" = true ] && [ -d "${config_dir}" ]; then
	echo "Removing the variable files of ${config_dir}"
	find "${config_dir}" -maxdepth 1 -type f \
		\( -name '*.yml' -o -name '*.yaml' -o -name '*.json' \
		-o -name vault-password \) -print -delete
fi
