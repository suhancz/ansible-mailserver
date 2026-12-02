#!/bin/bash
# Runs the Ansible role against this container. It is started by
# mailserver-converge.service on every start of the container and does nothing
# when the variables did not change since the last successful run in this
# container. See docs/container.md.
set -euo pipefail

vars_file=/config/vars.yml
state_dir=/var/lib/mailserver-state
secrets_file="${state_dir}/secrets.yml"
marker=/etc/mailserver-converged.sha256

install -d -m 0700 "${state_dir}"

# The role generates these passwords into /tmp when they are not set, which is
# lost with the container. They are created once here, kept on the persistent
# volume of the state directory and handed to the role as variables.
if [ ! -s "${secrets_file}" ]; then
	umask 077
	for name in powerdns_db_password powerdns_api_key mysql_root_password \
		mariabackup_password; do
		value="$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-32)"
		echo "${name}: \"${value}\""
	done >"${secrets_file}"
fi

current="$(cat "${vars_file}" "${secrets_file}" | sha256sum | cut -d' ' -f1)"
if [ -f "${marker}" ] && [ "$(cat "${marker}")" = "${current}" ]; then
	echo 'The container is already configured with these variables'
	exit 0
fi

export ANSIBLE_ROLES_PATH=/opt/ansible/roles
export ANSIBLE_LOCALHOST_WARNING=False
export ANSIBLE_INVENTORY_UNPARSED_WARNING=False

# Modern ansible-core runs modules on Python 3.12; its DNF helper can use
# the older system interpreter for the distribution's DNF bindings.
ansible-playbook -i localhost, -c local \
	-e ansible_python_interpreter=/usr/bin/python3.12 \
	-e '{"mailserver_container": true}' \
	-e "@${secrets_file}" -e "@${vars_file}" \
	/opt/ansible/playbook.yml

echo "${current}" >"${marker}"
