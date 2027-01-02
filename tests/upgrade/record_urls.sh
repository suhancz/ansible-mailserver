#!/bin/bash
# Records how the machine serves the addresses of the old Horde and of the
# services of Kolab: the Apache configs, the aliases, the virtual hosts and the
# HTTP status of the candidate addresses. Run it inside the test container,
# before and after the upgrade: record_urls.sh before|after. It only prints
# (every line starts with "##### urls-<label>: ") and never fails.
# Part of the permanent upgrade test (todo/upgrade-test.md).
set +e
label="${1:-before}"
domain="${2:-example.test}"

{
	echo 'snippets in /etc/httpd/conf.d'
	ls -l /etc/httpd/conf.d
	echo 'aliases, rewrites and redirects in /etc/httpd/conf.d'
	grep -rn -E '^[[:space:]]*(Alias|ScriptAlias|RedirectMatch|Redirect|RewriteRule)' /etc/httpd/conf.d
	echo 'virtual hosts'
	httpd -S 2>&1
	echo 'Horde install directories'
	ls -ld /usr/share/horde /var/www/horde /etc/horde 2>&1
	for host in "${domain}" "horde.${domain}" "kolab.${domain}" "autodiscover.${domain}"; do
		for path in / /horde/ /horde/rpc.php /horde/rpc.php/principals/ \
			/horde/rpc.php/calendars/ /horde/kronolith/ /horde/turba/ /horde/nag/ \
			/horde/mnemo/ /horde/imp/ /rpc.php /rpc/principals/ /kronolith/ \
			/Microsoft-Server-ActiveSync /autodiscover/autodiscover.xml \
			/.well-known/caldav /.well-known/carddav /principals/ /calendars/ \
			/addressbooks/ /iRony/ /roundcubemail/ /kolab-webadmin/ /freebusy/ \
			/webmail /admin; do
			code="$(curl -sk -o /dev/null --max-time 20 \
				--resolve "${host}:443:127.0.0.1" \
				-w '%{http_code} %{redirect_url}' "https://${host}${path}" 2>&1)"
			echo "${host}${path} -> ${code}"
		done
	done
} 2>&1 |
	# The login redirects of Horde carry a time and a hash that change on every
	# request, which would show in the diff before and after the upgrade
	sed -E -e 's/%3F_t%3D[0-9]+%26_h%3D[A-Za-z0-9_-]+/%3F_t%3DT%26_h%3DH/' \
		-e 's/horde_logout_token=.*$/horde_logout_token=X/' |
	cut -c1-300 | sed "s/^/##### urls-${label}: /"
