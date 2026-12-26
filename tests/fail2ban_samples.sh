#!/bin/bash
# Makes failed logins against the services of the test container that face the
# Internet, from a source address of their own, and prints what the services
# write to their logs and what the fail2ban filters make of it. It runs after
# the deploy of tests/container_deploy.sh (step of
# .github/workflows/tests-container.yml), when the container testhost is up.
# The jails of tasks/security/fail2ban.yml are written from the lines that it
# prints. It only prints and never fails. Every line starts with
# "##### fail2ban-sample: "; tests/ci_log_to_json.py puts such lines at the top
# of the events of test-container.json, after the masking of tests/mask_log.sh.
# Never run this on a real server.
set -u

name=testhost
vars_file=tests/extra_vars.yml
domain="$(sed -n 's/^mailserver_domain: *//p' "${vars_file}")"
web="kolab.${domain}"
src=198.51.100.7
bad=ci-nosuchuser
wrong=ci-wrong-password

say() {
	cut -c1-480 | sed 's/^/##### fail2ban-sample: /'
}

# curl in the container, from the source address of the test
c() {
	docker exec "${name}" curl -sk --max-time 20 --interface "${src}" "$@"
}

attack_mail() {
	local round url
	for round in 1 2; do
		for url in imap://127.0.0.1:143 imaps://127.0.0.1:993 \
			pop3://127.0.0.1:110 pop3s://127.0.0.1:995 ftp://127.0.0.1:21; do
			c --ssl "${url}/" -u "${bad}:${wrong}" -o /dev/null
			echo "${url} round ${round} exit=$?"
		done
		for url in smtp://127.0.0.1:25 smtp://127.0.0.1:587 smtps://127.0.0.1:465; do
			c --ssl "${url}" -u "${bad}:${wrong}" \
				--mail-from "ci@${domain}" --mail-rcpt "ci@${domain}" \
				-T /dev/null -o /dev/null
			echo "${url} round ${round} exit=$?"
		done
	done
}

attack_web() {
	local jar=/tmp/ci-roundcube.jar page token path round
	page="$(c -L --resolve "${web}:443:127.0.0.1" -c "${jar}" -b "${jar}" \
		"https://${web}/roundcubemail/")"
	token="$(grep -o 'name="_token" value="[^"]*"' <<<"${page}" | head -n 1 |
		sed 's/.*value="//; s/"$//')"
	echo "roundcube login page: ${#page} bytes, token found: ${token:+yes}${token:-no}"
	for round in 1 2; do
		c --resolve "${web}:443:127.0.0.1" -c "${jar}" -b "${jar}" -o /dev/null \
			-w "roundcube login round ${round} http=%{http_code}\n" \
			--data-urlencode "_token=${token}" \
			-d '_task=login&_action=login&_timezone=UTC&_url=' \
			--data-urlencode "_user=${bad}" --data-urlencode "_pass=${wrong}" \
			"https://${web}/roundcubemail/?_task=login"
	done
	for round in 1 2; do
		for path in /iRony/ /Microsoft-Server-ActiveSync /chwala/ /freebusy/ \
			/webdav/ /poweradmin/ /kolab-webadmin/; do
			c --resolve "${web}:443:127.0.0.1" -u "${bad}:${wrong}" -o /dev/null \
				-w "basic auth round ${round} http=%{http_code} ${path}\n" \
				"https://${web}${path}"
		done
	done
	# The DynDNS endpoint (its own virtual host, login through PAM and SSSD)
	for round in 1 2; do
		c -L --resolve "dyndns.${domain}:443:127.0.0.1" \
			-u "${bad}:${wrong}" -o /dev/null \
			-w "dyndns round ${round} http=%{http_code}\n" \
			"https://dyndns.${domain}/dynamic_update.php?hostname=ci.${bad}.dyndns.${domain}&myip=192.0.2.1"
	done
}

attack_ssh() {
	local round
	for round in 1 2 3; do
		docker exec "${name}" ssh -b "${src}" -o BatchMode=yes \
			-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
			-o ConnectTimeout=5 "${bad}@127.0.0.1" true
		echo "ssh round ${round} exit=$?"
	done
}

# The lines of the logs that name the source address or the user of the test
collect() {
	docker exec "${name}" bash -c '
		src="$1"
		bad="$2"
		echo "log files: $(ls -d /var/log/maillog /var/log/secure /var/log/messages \
			/var/log/vsftpd.log /var/log/httpd/* /var/log/roundcubemail/* \
			/var/log/guam/* /var/log/iRony/* /var/log/kolab-syncroton/* \
			/var/log/kolab-webadmin/* 2>/dev/null | tr "\n" " ")"
		for f in /var/log/maillog /var/log/secure /var/log/messages \
			/var/log/vsftpd.log /var/log/httpd/*_log /var/log/httpd/*.log \
			/var/log/roundcubemail/* /var/log/guam/* /var/log/iRony/* \
			/var/log/kolab-syncroton/* /var/log/kolab-webadmin/*; do
			[ -f "$f" ] || continue
			echo "== $f"
			grep -h -F -e "$src" -e "$bad" "$f" | tail -n 12
		done
		echo "== journal (services that log to the journal only)"
		journalctl --no-pager -o short -n 2000 |
			grep -F -e "$src" -e "$bad" | tail -n 40
	' _ "${src}" "${bad}"
}

# What the filters of the jails of the role make of the logs: the counts of
# fail2ban-regex and the lines about the test user that the filter missed
check_filters() {
	local pair log filter
	for pair in /var/log/secure:sshd /var/log/maillog:postfix \
		/var/log/maillog:postfix-sasl /var/log/maillog:cyrus-imap \
		/var/log/maillog:sieve /var/log/roundcubemail/errors.log:roundcube-auth \
		/var/log/httpd/error_log:apache-auth \
		/var/log/httpd/dyndns_error.log:apache-auth /var/log/vsftpd.log:vsftpd \
		/var/log/mongodb/mongod.log:mongodb-auth-json; do
		log="${pair%%:*}"
		filter="${pair##*:}"
		echo "fail2ban-regex ${filter} on ${log}:"
		docker exec "${name}" bash -c "
			if [ -f '${log}' ]; then
				fail2ban-regex '${log}' '${filter}' 2>&1 |
					grep -E '^(Lines:|Failregex:|ERROR)'
				echo 'missed lines about the test user:'
				fail2ban-regex '${log}' '${filter}' --print-all-missed 2>&1 |
					grep -F '${bad}' | head -n 5
			else
				echo 'no such log file'
			fi"
	done
}

# MongoDB logs a failed login as one JSON line (version 4.4 and later) with the
# address in attr.remote; a container job has no failed MongoDB login in its
# log, so the line of a failed login is made here (a documentation address)
# and the filter of the jail reads it from a file in the container. The result
# is a line that says whether the filter matches the JSON format.
# The line of a failed login; the argument is its error message
mongodb_login_line() {
	local line stamp
	stamp="$(date -u +%Y-%m-%dT%H:%M:%S.000+00:00)"
	# shellcheck disable=SC2016
	line='{"t":{"$date":"'"${stamp}"'"},"s":"I","c":"ACCESS","id":20249,'
	line+='"ctx":"conn187","msg":"Authentication failed","attr":{'
	line+='"mechanism":"SCRAM-SHA-256","principalName":"ci-nosuchuser",'
	line+='"authenticationDatabase":"admin","remote":"192.0.2.10:60054",'
	line+='"extraInfo":{},"error":"'"$1"'"}}'
	printf '%s' "${line}"
}

# Three lines: a wrong password (counted), the line that MongoDB writes first
# for a user that does not exist (it has no address: not counted), and the
# failed login that follows it (counted). Two lines match and one is missed.
check_mongodb_sample() {
	local line unknown
	# shellcheck disable=SC2016
	unknown='{"t":{"$date":"2024-04-30T13:54:00.634+02:00"},"s":"I", '
	unknown+='"c":"ACCESS", "id":20251, "ctx":"conn117","msg":"Supported SASL '
	unknown+='mechanisms requested for unknown user","attr":{"user":{'
	unknown+='"user":"ci-nosuchuser","db":"admin"}}}'
	line="$(mongodb_login_line 'AuthenticationFailed: SCRAM authentication failed')"
	line+=$'\n'"${unknown}"$'\n'
	line+="$(mongodb_login_line 'UserNotFound: Could not find user \"ci-nosuchuser\" for db \"admin\"')"
	echo 'fail2ban-regex mongodb-auth-json on the sample lines of failed logins:'
	echo "${line}"
	printf '%s\n' "${line}" | docker exec -i "${name}" bash -c '
		cat > /tmp/mongod-sample.log
		out="$(fail2ban-regex /tmp/mongod-sample.log mongodb-auth-json 2>&1)"
		echo "${out}" | grep -E "^(Lines:|Failregex:|Date template|ERROR)"
		if echo "${out}" | grep -Eq "Lines: 3 lines, 0 ignored, 2 matched, 1 missed"; then
			echo "mongodb-auth sample: matched as expected (2 failures, the line of the unknown user left)"
		else
			echo "mongodb-auth sample: NOT matched as expected (2 matched, 1 missed)"
		fi
		rm -f /tmp/mongod-sample.log'
}

{
	echo 'source address on the loopback of the container'
	docker exec "${name}" ip addr add "${src}/32" dev lo
	echo 'fail2ban state'
	docker exec "${name}" systemctl is-active fail2ban
	docker exec "${name}" fail2ban-client status
	attack_mail
	attack_web
	attack_ssh
	sleep 5
	collect
	check_filters
	check_mongodb_sample
	echo 'fail2ban state after the logins'
	docker exec "${name}" fail2ban-client status
} 2>&1 | say
