#!/bin/bash
# Runs the Ansible role against this container. It is started by
# mailserver-converge.service on every start of the container and does nothing
# when the input did not change since the last successful run in this
# container. See docs/container.md.
set -euo pipefail

config_dir=/config
state_dir=/var/lib/mailserver-state
secrets_file="${state_dir}/secrets.yml"
marker=/etc/mailserver-converged.sha256
# The value of one `-e` of ansible-playbook: key=value pairs, JSON, YAML or
# @file. The service passes it on from the environment of the container.
extra_vars="${MAILSERVER_EXTRA_VARS:-}"

if [ -z "$(find "${config_dir}" -maxdepth 1 -type f \
	\( -name '*.yml' -o -name '*.yaml' -o -name '*.json' \) -print -quit)" ] &&
	[ -z "${extra_vars}" ]; then
	echo "No variables: put *.yml, *.yaml or *.json files in ${config_dir}" \
		'or set MAILSERVER_EXTRA_VARS' >&2
	exit 1
fi

install -d -m 0700 "${state_dir}"

# The role generates these passwords into /tmp when they are not set, which is
# lost with the container. They are created once here, kept on the persistent
# volume of the state directory and loaded by the playbook before the variables
# of the administrator, which win.
if [ ! -s "${secrets_file}" ]; then
	umask 077
	for name in powerdns_db_password powerdns_api_key mysql_root_password \
		mariabackup_password; do
		value="$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-32)"
		echo "${name}: \"${value}\""
	done >"${secrets_file}"
fi

current="$({
	find "${config_dir}" -maxdepth 1 -type f -print0 | sort -z |
		xargs -0 cat "${secrets_file}"
	printf '%s' "${extra_vars}"
} | sha256sum | cut -d' ' -f1)"
if [ -f "${marker}" ] && [ "$(cat "${marker}")" = "${current}" ]; then
	echo 'The container is already configured with this input'
	exit 0
fi

export ANSIBLE_ROLES_PATH=/opt/ansible/roles
export ANSIBLE_LOCALHOST_WARNING=False
export ANSIBLE_INVENTORY_UNPARSED_WARNING=False

# A password file for Ansible Vault is optional
args=()
if [ -f "${config_dir}/vault-password" ]; then
	args+=(--vault-password-file "${config_dir}/vault-password")
fi
if [ -n "${extra_vars}" ]; then
	echo 'Using extra vars from MAILSERVER_EXTRA_VARS'
	args+=(-e "${extra_vars}")
fi

# Modern ansible-core runs modules on Python 3.12; its DNF helper can use
# the older system interpreter for the distribution's DNF bindings.
# What belongs to the container is set last, so it wins; the variables of the
# role come from the playbook (files) and MAILSERVER_EXTRA_VARS.
ansible-playbook -i localhost, -c local \
	"${args[@]}" \
	-e ansible_python_interpreter=/usr/bin/python3.12 \
	-e '{"mailserver_container": true}' \
	/opt/ansible/playbook.yml

echo "${current}" >"${marker}"
