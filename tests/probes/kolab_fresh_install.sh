#!/usr/bin/env bash
# Fresh Kolab 16 install probe. It runs inside the systemd AlmaLinux 8
# container of .github/workflows/probe.yml and follows the order of the role:
# repositories, packages, MariaDB, setup-kolab, then the Postfix settings of
# tasks/kolab/main.yml and tasks/mail/postfix.yml. Every stage is logged and a
# failed stage does not stop the later ones. All passwords are test dummies.
# Not part of the probe: DNS, SSL, WireGuard, backups, ElasticSearch and the
# other services of the role, and the LDAP files of the Postfix patch.
set -uo pipefail

role_dir="${ROLE_DIR:-/roles/ansible_mailserver}"
fqdn=mail.example.test
domain=example.test
mysql_root_pw=ProbeMysqlRoot1
ldap_admin_pw=ProbeLdapAdmin1
snap=/tmp/snapshots
failed=()

cat > /tmp/apply_role_postfix.py << 'PY'
import subprocess
import sys

import yaml

path, name = sys.argv[1], sys.argv[2]
for task in yaml.safe_load(open(path)):
    if task.get("name") != name:
        continue
    if "loop" in task:
        for item in task["loop"]:
            value = " ".join(str(item["value"]).split())
            if "{{" in value:
                print("SKIPPED (needs Jinja):", item["key"])
                continue
            print("postconf -e", item["key"], "=", value)
            setting = "%s = %s" % (item["key"], value)
            subprocess.run(["postconf", "-e", setting], check=True)
    else:
        spec = task["ansible.builtin.blockinfile"]
        begin = spec["marker"].replace("{mark}", "BEGIN")
        end = spec["marker"].replace("{mark}", "END")
        with open(spec["path"]) as handle:
            present = begin in handle.read()
        if present:
            print("block already present:", begin)
        else:
            with open(spec["path"], "a") as handle:
                handle.write(begin + "\n" + spec["block"] + end + "\n")
            print("block appended to", spec["path"])
    print("applied task:", name)
    break
else:
    sys.exit("task not found: " + name)
PY

stage() {
	local name="$1"
	shift
	echo
	echo "##### STAGE: ${name}"
	if "$@"; then
		echo "##### STAGE OK: ${name}"
	else
		echo "##### STAGE FAILED (rc=$?): ${name}"
		failed+=("$name")
	fi
}

repos() (
	set -eu
	dnf -y install --setopt=strict=0 yum-utils dnf-plugins-core \
		epel-release elrepo-release python3-pyyaml
	rpm --import https://mirror.apheleia-it.ch/repos/Kolab:/16/key.asc
	dnf -y install \
		https://mirror.apheleia-it.ch/repos/Kolab:/16/kolab-16-for-el8.rpm
	dnf -y --nogpgcheck install \
		https://rpms.remirepo.net/enterprise/remi-release-8.rpm
	dnf config-manager --set-enable powertools
	dnf -y copr enable @389ds/389-directory-server
	dnf repolist
)

php_stream() (
	set -u
	echo '=== php module streams available ==='
	dnf module list php
	echo '=== which php stream lets kolab install (dry run, nothing is installed) ==='
	chosen=
	for stream in remi-7.2 7.3 remi-7.3 remi-7.4 remi-8.0 remi-8.1 remi-8.2 \
		remi-8.3 remi-8.4 remi-8.5; do
		dnf -y module reset php > /dev/null 2>&1
		if ! dnf -y module enable "php:${stream}" > /dev/null 2>&1; then
			echo "php:${stream}: stream not available"
			continue
		fi
		dnf --assumeno install kolab > /tmp/dry-run.out 2>&1
		if grep -q -e 'Problem' -e 'Error:' /tmp/dry-run.out; then
			echo "php:${stream}: kolab does NOT resolve"
			grep -m1 -A4 'Problem' /tmp/dry-run.out
		else
			echo "php:${stream}: kolab resolves"
			case "$stream" in
				remi-7.2) ;;
				*) [ -n "$chosen" ] || chosen="$stream" ;;
			esac
		fi
	done
	echo "chosen php stream (first one of 7.3 or newer that resolves): ${chosen:-none}"
	dnf -y module reset php
	[ -n "$chosen" ] || exit 1
	dnf -y module enable "php:${chosen}"
	echo "$chosen" > /tmp/php-stream
)

packages() (
	set -eu
	echo '=== enabled module streams ==='
	dnf module list --enabled
	echo '=== strict install of kolab alone: shows a dependency problem ==='
	dnf -y install kolab
	echo '=== the other packages of the role, skipping what cannot be installed ==='
	dnf -y install --setopt=strict=0 kolab php-kolabformat php72-php-fpm \
		libkolabxml libkolab php-kolab php72-php-pecl-memcache postfix \
		postfix-ldap postfix-perl-scripts mailx mariadb-server mariadb \
		python3-mysqlclient httpd mod_ssl mod_ldap memcached redis \
		pypolicyd-spf postgrey opendkim opendkim-tools opendmarc \
		spamassassin spamass-milter amavisd-milter clamav-milter \
		clamav-update cyrus-sasl-ldap openldap openldap-clients \
		openldap-servers sssd sssd-ldap oddjob-mkhomedir nss-pam-ldapd \
		bind-utils python3-pyyaml
	rpm -q kolab kolab-mta postfix mariadb-server
)

versions() (
	grep PRETTY_NAME /etc/os-release
	rpm -qa | grep -i -e '^kolab' -e pykolab -e '^postfix' -e 389-ds \
		-e cyrus-imapd -e wallace -e mariadb-server -e '^php-kolab' \
		-e '^php-common' -e '^roundcubemail' |
		sort
	true
)

network() (
	echo "hostname: $(hostname)"
	getent hosts "$fqdn"
)

mariadb() (
	set -eu
	systemctl enable --now mariadb
	mysql -e "CREATE USER IF NOT EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '${mysql_root_pw}'; GRANT ALL ON *.* TO 'root'@'127.0.0.1' WITH GRANT OPTION; ALTER USER 'root'@'localhost' IDENTIFIED BY '${mysql_root_pw}'; FLUSH PRIVILEGES;"
	mysql -h 127.0.0.1 -uroot -p"${mysql_root_pw}" -e 'SELECT VERSION()'
)

setup_kolab() (
	rc=0
	timeout 1200 setup-kolab --default --timezone=Europe/Zurich \
		--mysqlserver=existing --mysqlhost=127.0.0.1 \
		--mysqlrootpw="${mysql_root_pw}" \
		--directory-manager-pwd="${ldap_admin_pw}" \
		--fqdn="${fqdn}" --domain="${domain}" \
		> /tmp/setup-kolab.out 2>&1 || rc=$?
	tail -n 150 /tmp/setup-kolab.out
	echo "setup-kolab rc=${rc}"
	[ "$rc" -eq 0 ]
)

services() (
	for unit in mariadb postfix cyrus-imapd kolabd kolab-saslauthd wallace \
		httpd php72-php-fpm php-fpm memcached; do
		echo "${unit}: $(systemctl is-active "$unit" 2>&1)"
	done
	systemctl list-units 'dirsrv@*' --no-legend --no-pager
	systemctl --failed --no-legend --no-pager
	true
)

listener_view() (
	label="$1"
	echo "=== ${label}: what each Postfix listener uses ==="
	for svc in smtp submission smtps; do
		if [ -z "$(postconf -M "${svc}/inet" 2>/dev/null)" ]; then
			echo "${svc}: no inet service in master.cf"
			continue
		fi
		for param in smtpd_client_restrictions smtpd_helo_restrictions \
			smtpd_sender_restrictions smtpd_recipient_restrictions \
			smtpd_relay_restrictions smtpd_data_restrictions smtpd_milters; do
			override="$(postconf -P | grep "^${svc}/inet/${param} = " || true)"
			if [ -n "$override" ]; then
				echo "OVERRIDE ${override}"
			else
				echo "inherits ${svc}/inet/${param} = $(postconf -h "$param")"
			fi
		done
	done
)

snapshot() (
	label="$1"
	dir="${snap}/${label}"
	mkdir -p "$dir"
	postconf -n > "${dir}/main.cf.effective"
	sed '/^#/d;/^$/d' /etc/postfix/master.cf > "${dir}/master.cf"
	echo "=== ${label}: global restriction parameters ==="
	postconf smtpd_client_restrictions smtpd_helo_restrictions \
		smtpd_sender_restrictions smtpd_recipient_restrictions \
		smtpd_relay_restrictions smtpd_data_restrictions smtpd_milters \
		content_filter authorized_submit_users
	listener_view "$label"
	echo "=== ${label}: all per-service overrides of master.cf ==="
	postconf -P
	echo "=== ${label}: master.cf without comments ==="
	cat "${dir}/master.cf"
	echo "=== ${label}: postconf -n ==="
	cat "${dir}/main.cf.effective"
	if postfix check 2>&1; then
		echo "postfix check: OK"
	fi
)

kolab_facts() (
	echo '=== kolab.conf section [kolab_smtp_access_policy] ==='
	sed -n '/^\[kolab_smtp_access_policy\]/,/^\[/p' /etc/kolab/kolab.conf |
		head -n 40
	echo '=== Postfix references to the access policy ==='
	grep -n -i 'policy' /etc/postfix/master.cf /etc/postfix/main.cf || true
	echo '=== owners of setup-kolab and of the policy script ==='
	command -v setup-kolab
	rpm -qf "$(command -v setup-kolab)"
	find / -xdev -name 'kolab_smtp_access_policy*' -o -name 'setup_mta.py' |
		while read -r file; do
			echo "${file}: $(rpm -qf "$file" 2>&1)"
		done
	true
)

role_settings() (
	set -eu
	python3 /tmp/apply_role_postfix.py "${role_dir}/tasks/kolab/main.yml" \
		'Patch Postfix main.cf'
	python3 /tmp/apply_role_postfix.py "${role_dir}/tasks/mail/postfix.yml" \
		'Configure Postfix main.cf'
	python3 /tmp/apply_role_postfix.py "${role_dir}/tasks/mail/postfix.yml" \
		'Start SPF policy daemon with Postfix'
)

role_diff() (
	echo '=== main.cf: effect of the role settings ==='
	diff -u "${snap}/after-setup-kolab/main.cf.effective" \
		"${snap}/after-role-settings/main.cf.effective" || true
	echo '=== master.cf: effect of the role settings ==='
	diff -u "${snap}/after-setup-kolab/master.cf" \
		"${snap}/after-role-settings/master.cf" || true
)

logs() (
	echo '=== maillog (last 80 lines) ==='
	tail -n 80 /var/log/maillog 2>&1
	echo '=== kolab logs ==='
	ls -l /var/log/kolab 2>&1
	tail -n 60 /var/log/kolab/pykolab.log 2>&1
	echo '=== dirsrv errors ==='
	tail -n 60 /var/log/dirsrv/slapd-*/errors 2>&1
	echo '=== journal (last 150 lines) ==='
	journalctl --no-pager -n 150 2>&1
	true
)

stage repositories repos
stage php-stream php_stream
stage packages packages
stage versions versions
stage network network
stage mariadb mariadb
stage setup-kolab setup_kolab
stage services services
stage snapshot-after-setup-kolab snapshot after-setup-kolab
stage kolab-facts kolab_facts
stage role-settings role_settings
stage snapshot-after-role-settings snapshot after-role-settings
stage role-diff role_diff
stage logs logs

echo
echo '##### SUMMARY'
if [ "${#failed[@]}" -eq 0 ]; then
	echo 'all stages ok'
else
	printf 'failed stage: %s\n' "${failed[@]}"
	exit 1
fi
