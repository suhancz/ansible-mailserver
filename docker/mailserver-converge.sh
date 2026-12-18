#!/bin/bash
# Runs the install script of the role against this container. It is started by
# mailserver-converge.service on every start of the container and does nothing
# when the input did not change since the last successful run in this
# container. See docs/container.md.
#
# The input (the variable files in /config and MAILSERVER_EXTRA_VARS) is only
# needed while the role runs. When the run has succeeded, or the container is
# already configured, /config is unmounted and the environment variable is
# removed from the environment that systemd gives to the services, so nothing
# of the input stays reachable in the running container.
set -euo pipefail

config_dir=/config
state_dir=/var/lib/mailserver-state
secrets_file="${state_dir}/secrets.yml"
marker=/etc/mailserver-converged.sha256
# One `-e` of ansible-playbook: a JSON or YAML mapping, or @file. The service
# passes it on from the environment of the container; install.sh reads it.
extra_vars="${MAILSERVER_EXTRA_VARS:-}"
# Optional, for tests: a comma-separated list of tags of the role. Only the
# tasks with these tags (and those tagged always) run. Not for a real server,
# which needs the whole role.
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
# lost with the container. They are created once here, kept on the persistent
# volume of the state directory and loaded by install.sh before the variables
# of the administrator, which win.
if [ ! -s "${secrets_file}" ]; then
	umask 077
	for name in powerdns_db_password powerdns_api_key mysql_root_password \
		mariabackup_password; do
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

if [ -n "${extra_vars}" ]; then
	echo 'Using extra vars from MAILSERVER_EXTRA_VARS'
fi

if [ -n "${tags}" ]; then
	echo "Running only the tags: ${tags}"
	export ANSIBLE_RUN_TAGS="${tags}"
fi

# The first run of a container from the image: the packages of the image have
# installed the units and created the data directories of the services, but
# nothing is configured, so there is nothing to back up before the deploy
# (install.sh --packages-only creates the marker at the build)
image_marker=/etc/mailserver-image-unconfigured
extra=()
if [ -f "${image_marker}" ]; then
	extra+=(-e '{"mailserver_backup_before_deploy": false}')
fi

# The tooling and the packages are in the image (install.sh --tooling-only and
# --packages-only at build time)
bash /opt/ansible/roles/ansible_mailserver/install.sh \
	--container --skip-tooling ${extra[@]+"${extra[@]}"} \
	--config "${config_dir}" --secrets-file "${secrets_file}"

rm -f "${image_marker}"
echo "${current}" >"${marker}"
hide_input
