#!/bin/bash
# Runs the role against this container. It is started by
# mailserver-converge.service on every start of the container and does nothing
# when the input did not change since the last successful run in this
# container. See docs/container.md.
#
# The input is the variable files in /config (*.yml, *.yaml, *.json) and the
# variable MAILSERVER_EXTRA_VARS (one -e of ansible-playbook: a JSON or YAML
# mapping). It is only needed while the role runs. When the run has succeeded,
# or the container is already configured, /config is unmounted and the
# environment variable is removed from the environment that systemd gives to
# the services, so nothing of the input stays reachable in the running
# container.
set -euo pipefail

config_dir=/config
state_dir=/var/lib/mailserver-state
secrets_file="${state_dir}/secrets.yml"
marker=/etc/mailserver-converged.sha256
extra_vars="${MAILSERVER_EXTRA_VARS:-}"
# Optional, for tests: a comma-separated list of tags of the role. Not for a
# real server, which needs the whole role.
tags="${MAILSERVER_TAGS:-}"

hide_input() {
	systemctl unset-environment MAILSERVER_EXTRA_VARS 2>/dev/null || true
	if mountpoint -q "${config_dir}"; then
		umount "${config_dir}" ||
			echo "Could not unmount ${config_dir}; it stays reachable" >&2
	elif find "${config_dir}" -maxdepth 1 -type f -print -quit 2>/dev/null |
		grep -q .; then
		echo "${config_dir} is not a mount: its files stay in the container" >&2
	fi
}

# The input was hidden after the first run of this container
if [ -f "${marker}" ] && ! mountpoint -q "${config_dir}" &&
	[ -z "${extra_vars}" ]; then
	echo 'The input is hidden; recreate the container to apply changes'
	exit 0
fi

if [ -z "$(find "${config_dir}" -maxdepth 1 -type f \
	\( -name '*.yml' -o -name '*.yaml' -o -name '*.json' \) -print -quit)" ] &&
	[ -z "${extra_vars}" ]; then
	echo "No variables: put *.yml, *.yaml or *.json files in ${config_dir}" \
		'or set MAILSERVER_EXTRA_VARS' >&2
	exit 1
fi

install -d -m 0700 "${state_dir}"

# The role generates these passwords into /tmp when they are not set, which is
# lost with the container. They are created once here and kept on the
# persistent volume of the state directory; a value of the administrator wins.
if [ ! -s "${secrets_file}" ]; then
	umask 077
	for name in postfixadmin_db_password horde_db_password \
		powerdns_db_password powerdns_api_key mysql_root_password \
		ldap_admin_password mariabackup_password horde_secret_key; do
		value="$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-32)"
		echo "${name}: \"${value}\""
	done >"${secrets_file}"
fi

# The hash covers the generated passwords, which are random, so it does not
# help to guess the passwords of the administrator
current="$({
	find "${config_dir}" -maxdepth 1 -type f -print0 | sort -z |
		xargs -0 cat "${secrets_file}"
	printf '%s' "${extra_vars}"
	printf '%s' "${tags}"
} | sha256sum | cut -d' ' -f1)"
if [ -f "${marker}" ] && [ "$(cat "${marker}")" = "${current}" ]; then
	echo 'The container is already configured with this input'
	hide_input
	exit 0
fi

# The order is the order of precedence: the generated passwords, the files of
# the administrator, then the extra vars
args=(-e "@${secrets_file}")
while IFS= read -r -d '' file; do
	args+=(-e "@${file}")
done < <(find "${config_dir}" -maxdepth 1 -type f \
	\( -name '*.yml' -o -name '*.yaml' -o -name '*.json' \) -print0 | sort -z)
if [ -n "${extra_vars}" ]; then
	echo 'Using extra vars from MAILSERVER_EXTRA_VARS'
	args+=(-e "${extra_vars}")
fi
if [ -n "${tags}" ]; then
	echo "Running only the tags: ${tags}"
	args+=(--tags "${tags}")
fi

# The modules run with the Python 3.12 of the image (files/dnf/controller.txt
# and files/python/requirements-controller.txt)
# The playbook is written here and not kept as a file of the repository: a
# playbook next to the role makes ansible-lint look for the role in the folder
# of the playbook
playbook=/run/mailserver-playbook.yml
cat >"${playbook}" <<'EOF'
---
- name: Install the mail server with the role
  hosts: all
  gather_facts: true
  roles:
    - ansible_mailserver
EOF
export ANSIBLE_ROLES_PATH=/opt/ansible/roles
export ANSIBLE_FORCE_COLOR=0
# The collections of the role are in this folder (the Dockerfile installs them
# there). The script of the role checks that they are all there and downloads
# the missing ones (Galaxy, then git) before the playbook runs.
export ANSIBLE_COLLECTIONS_PATH=/usr/share/ansible/collections
role_dir="${ANSIBLE_ROLES_PATH}/ansible_mailserver"
bash "${role_dir}/collections/install.sh" \
	"${role_dir}/collections/requirements.yml" "${ANSIBLE_COLLECTIONS_PATH}"
# The time of every task and a list of the slowest ones at the end of the run
# (callback profile_tasks of ansible.posix), for the log of the CI
export ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks
export PROFILE_TASKS_TASK_OUTPUT_LIMIT=50
ansible-playbook -i localhost, -c local \
	-e ansible_python_interpreter=/usr/bin/python3.12 \
	-e mailserver_container=true \
	"${args[@]}" "${playbook}"

echo "${current}" >"${marker}"
hide_input
