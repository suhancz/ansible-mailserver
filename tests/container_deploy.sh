#!/bin/bash
# Deploys the role in a container built from the Dockerfile, removes the
# container and starts a new one on the same volumes, and checks the services
# and the data after both starts (job "Deployment in a container" of
# .github/workflows/tests.yml). Never run this on a real server. Run it from the
# root of the repository, with Docker, after building the image:
#   docker build -t ansible-mailserver:ci . && bash tests/container_deploy.sh
set -euo pipefail

image=ansible-mailserver:ci
name=testhost
wait_minutes=60
vars_file=tests/extra_vars.yml
# The two values are plain scalars on one line of the file
host="$(sed -n 's/^mailserver_hostname: *//p' "${vars_file}")"
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
host="${host}.${domain}"

# The directories of docs/container.md that have to be persistent
paths=(
	/var/lib/mysql /var/lib/dirsrv /etc/dirsrv /var/lib/imap /var/spool/imap
	/var/spool/postfix /var/vmail /etc/letsencrypt /etc/opendkim
	/etc/wireguard /home /var/lib/mailserver-state /backup /etc/kolab
	/etc/roundcubemail /etc/iRony /etc/kolab-freebusy /etc/postfix
	/etc/opendmarc
)
volume_args=()
for path in "${paths[@]}"; do
	volume_args+=(-v "ci-$(echo "${path#/}" | tr '/' '-'):${path}")
done

# The extra vars go through the environment, as a user would give them with
# `docker run -e`; the value is the same as in the variable file
start_container() {
	docker run -d --name "${name}" --hostname "${host}" --privileged \
		--cgroupns=host --shm-size=2g --stop-signal=SIGRTMIN+3 \
		--tmpfs /run --tmpfs /run/lock --tmpfs /tmp \
		-v /sys/fs/cgroup:/sys/fs/cgroup:rw \
		-v "${PWD}/config:/config:ro" \
		-e 'MAILSERVER_EXTRA_VARS={"mailserver_no_log": false}' \
		"${volume_args[@]}" "${image}"
}

wait_converged() {
	local deadline state running
	deadline=$((SECONDS + wait_minutes * 60))
	while [ "${SECONDS}" -lt "${deadline}" ]; do
		running="$(docker inspect -f '{{.State.Running}}' "${name}")"
		if [ "${running}" != true ]; then
			echo 'The container stopped' >&2
			return 1
		fi
		state="$(docker exec "${name}" systemctl is-active \
			mailserver-converge.service || true)"
		echo "mailserver-converge.service: ${state}"
		case "${state}" in
		active) return 0 ;;
		failed) return 1 ;;
		esac
		sleep 30
	done
	echo 'The configuration did not finish in time' >&2
	return 1
}

check_services() {
	docker exec "${name}" systemctl is-active postfix cyrus-imapd httpd mariadb
}

# Shows how Apache serves the Kolab web components: the snippets that the
# Kolab packages put in /etc/httpd/conf.d, the aliases and virtual hosts, and
# the HTTP status of the paths of the components on the Kolab virtual host.
# It only prints (every line starts with kolab-web:) and never fails the test:
# which snippets the packages install is what it is there to show.
report_kolab_web() {
	local path
	echo 'kolab-web: snippets in /etc/httpd/conf.d'
	docker exec "${name}" ls -l /etc/httpd/conf.d || true
	echo 'kolab-web: aliases in /etc/httpd/conf.d and the virtual hosts'
	docker exec "${name}" bash -c \
		'grep -rn -E "^[[:space:]]*Alias" /etc/httpd/conf.d; httpd -S 2>&1' ||
		true
	echo 'kolab-web: HTTP status of the paths on the Kolab virtual host'
	for path in / /roundcubemail/ /iRony/ /chwala/ /freebusy/ \
		/kolab-webadmin/ /Microsoft-Server-ActiveSync \
		/.well-known/caldav /.well-known/carddav; do
		docker exec "${name}" curl -sk -o /dev/null \
			--resolve "kolab.${domain}:443:127.0.0.1" \
			-w "kolab-web: %{http_code} ${path}\n" \
			"https://kolab.${domain}${path}" ||
			echo "kolab-web: no answer ${path}"
	done
}

# The service has to have received the extra vars from the environment
check_extra_vars() {
	local journal
	journal="$(docker exec "${name}" journalctl -u mailserver-converge \
		--no-pager)"
	grep -q 'Using extra vars from MAILSERVER_EXTRA_VARS' <<<"${journal}"
}

# After the setup the input must not be reachable in the container any more:
# not the variable files, and not the extra vars in the environment of systemd
check_input_hidden() {
	local environment
	if docker exec "${name}" test -e /config/vars.yml; then
		echo '/config/vars.yml is still reachable' >&2
		return 1
	fi
	environment="$(docker exec "${name}" systemctl show-environment)"
	if grep -q MAILSERVER_EXTRA_VARS <<<"${environment}"; then
		echo 'MAILSERVER_EXTRA_VARS is still in the environment of systemd' >&2
		return 1
	fi
}

markers=(
	/home/persistence-marker
	/var/lib/mysql/persistence-marker
	/var/lib/imap/persistence-marker
)

mkdir -p config
cp "${vars_file}" config/vars.yml

start_container
wait_converged
check_extra_vars
check_input_hidden
check_services
report_kolab_web
docker exec "${name}" touch "${markers[@]}"
secrets_before="$(docker exec "${name}" \
	sha256sum /var/lib/mailserver-state/secrets.yml)"

docker stop --time 120 "${name}"
docker rm "${name}"

start_container
wait_converged
check_input_hidden
check_services
docker exec "${name}" ls "${markers[@]}"
secrets_after="$(docker exec "${name}" \
	sha256sum /var/lib/mailserver-state/secrets.yml)"
[ "${secrets_before}" = "${secrets_after}" ]
echo 'The data and the generated passwords survived the new container'
