#!/usr/bin/env bash
# Fresh Kolab 16 install probe. It runs inside the systemd AlmaLinux 8
# container of .github/workflows/probe.yml and follows the order of the role:
# repositories, packages, MariaDB, setup-kolab, then the Postfix settings of
# tasks/kolab/main.yml and tasks/mail/postfix.yml. The host is set up like
# mrak: SELinux disabled, system PHP from the module php:remi-8.3 and the
# side-by-side php74 FPM. At the end Piwigo and the single file filehost are
# tried on that PHP. Every stage is logged and a failed stage does not stop
# the later ones. All passwords are test dummies.
# Not part of the probe: DNS, SSL, WireGuard, backups, ElasticSearch and the
# other services of the role, and the LDAP files of the Postfix patch.
set -uo pipefail

role_dir="${ROLE_DIR:-/roles/ansible_mailserver}"
fqdn=mail.example.test
domain=example.test
mysql_root_pw=ProbeMysqlRoot1
ldap_admin_pw=ProbeLdapAdmin1
snap=/tmp/snapshots
php_target="${PHP_STREAM:-remi-8.3}"
php74=/opt/remi/php74/root/usr/bin/php
failed=()

cat >/tmp/apply_role_postfix.py <<'PY'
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

# The functions are subshells with set -e. They must not be called from an
# if or a ||, because that switches set -e off inside them.
stage() {
	local name="$1" rc
	shift
	echo
	echo "##### STAGE: ${name}"
	"$@"
	rc=$?
	if [ "$rc" -eq 0 ]; then
		echo "##### STAGE OK: ${name}"
	else
		echo "##### STAGE FAILED (rc=${rc}): ${name}"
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

host_setup() (
	set -eu
	mkdir -p /etc/selinux
	if [ -f /etc/selinux/config ]; then
		sed -i 's/^SELINUX=.*/SELINUX=disabled/' /etc/selinux/config
	else
		echo 'SELINUX=disabled' >/etc/selinux/config
	fi
	grep '^SELINUX=' /etc/selinux/config
	getenforce || true
)

php_stream() (
	set -u
	ok=no
	echo '=== php module streams available ==='
	dnf module list php
	echo "=== dry run of the kolab install per php stream (target: ${php_target}) ==="
	streams=("$php_target")
	for other in remi-8.3 remi-8.4; do
		[ "$other" = "$php_target" ] || streams+=("$other")
	done
	for stream in "${streams[@]}"; do
		dnf -y module reset php >/dev/null 2>&1
		if ! dnf -y module enable "php:${stream}" >/dev/null 2>&1; then
			echo "php:${stream}: stream not available"
			continue
		fi
		dnf --assumeno install kolab >/tmp/dry-run.out 2>&1
		if grep -q -e 'Problem' -e 'Error:' /tmp/dry-run.out; then
			echo "php:${stream}: kolab does NOT resolve"
			grep -m1 -A4 'Problem' /tmp/dry-run.out
		else
			echo "php:${stream}: kolab resolves"
			[ "$stream" != "$php_target" ] || ok=yes
		fi
	done
	dnf -y module reset php
	[ "$ok" = yes ] || exit 1
	dnf -y module enable "php:${php_target}"
	echo "enabled php stream: ${php_target}"
)

packages() (
	set -eu
	echo '=== enabled module streams ==='
	dnf module list --enabled
	echo '=== strict install of kolab alone, with retries for mirror errors ==='
	ok=no
	for attempt in 1 2 3; do
		if dnf -y install kolab; then
			ok=yes
			break
		fi
		echo "dnf install kolab failed (attempt ${attempt})"
		sleep 20
	done
	echo "strict install of kolab: ${ok}"
	echo '=== the other packages of the role and the php74 set of mrak ==='
	dnf -y install --setopt=strict=0 kolab php-kolabformat libkolabxml \
		libkolab php-kolab postfix postfix-ldap postfix-perl-scripts mailx \
		mariadb-server mariadb python3-mysqlclient httpd mod_ssl mod_ldap \
		memcached redis pypolicyd-spf postgrey opendkim opendkim-tools \
		opendmarc spamassassin spamass-milter amavisd-milter clamav-milter \
		clamav-update cyrus-sasl-ldap openldap openldap-clients \
		openldap-servers sssd sssd-ldap oddjob-mkhomedir nss-pam-ldapd \
		bind-utils python3-pyyaml unzip php-fpm php-pecl-memcache \
		php74-php-fpm php74-php-gd php74-php-pecl-imagick \
		php74-php-mysqlnd php74-php-mbstring php74-php-xml php74-php-intl \
		php74-php-zip php74-php-curl php74-php-json php74-php-opcache \
		php74-php-cli php74-php-ldap php74-php-pecl-memcache
	rpm -q kolab kolab-mta postfix mariadb-server php-fpm php74-php-fpm
)

versions() (
	grep PRETTY_NAME /etc/os-release
	rpm -qa | grep -i -e '^kolab' -e pykolab -e '^postfix' -e 389-ds \
		-e cyrus-imapd -e wallace -e mariadb-server -e '^php-kolab' \
		-e '^php-common' -e '^php74-php-common' -e '^roundcubemail' |
		sort
	echo '=== versions the Kolab repository offers ==='
	dnf repoquery --showduplicates \
		--qf '%{name}-%{version}-%{release} (%{repoid})' kolab \
		roundcubemail pykolab kolab-cli postfix-kolab php-kolabformat \
		'kolab-*release*' | sort -u
	echo '=== Kolab release directories on the mirror ==='
	curl -fsSL https://mirror.apheleia-it.ch/repos/ |
		grep -o 'Kolab:/[^"/ <]*' | sort -u || true
	true
)

php_check() (
	php -v | head -n 1
	"$php74" -v | head -n 1
	rpm -q php-kolabformat php-kolab libkolab libkolabxml || true
	php -m | grep -i kolab || echo 'no kolab extension in the system php'
	for bin in php "$php74"; do
		echo "roundcube autoload with ${bin}:"
		"$bin" -r 'require "/usr/share/roundcubemail/vendor/autoload.php"; echo "ok\n";' 2>&1 | head -n 5
	done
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
		>/tmp/setup-kolab.out 2>&1 || rc=$?
	tail -n 150 /tmp/setup-kolab.out
	echo "setup-kolab rc=${rc}"
	[ "$rc" -eq 0 ]
)

services() (
	for unit in mariadb postfix cyrus-imapd kolabd kolab-saslauthd wallace \
		httpd php-fpm php74-php-fpm memcached; do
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
	postconf -n >"${dir}/main.cf.effective"
	sed '/^#/d;/^$/d' /etc/postfix/master.cf >"${dir}/master.cf"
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

kolab_static() (
	echo '=== files of postfix-kolab ==='
	rpm -ql postfix-kolab | head -n 60
	file="$(rpm -ql kolab-cli | grep 'setup_mta.py$' | head -n 1)"
	echo "=== Postfix related lines of ${file} ==="
	grep -n -i -E 'submission|master|smtpd_|restriction|policy|postconf|main\.cf|template' "$file" | head -n 200
	echo '=== templates shipped for Postfix ==='
	rpm -ql kolab-cli | grep -i -E 'postfix|master|main\.cf|template' | head -n 40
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

apps() (
	set -eu
	systemctl enable --now php74-php-fpm php-fpm
	mkdir -p /var/www/html/0x0/files
	curl -fsSL -o /var/www/html/0x0/index.php \
		https://raw.githubusercontent.com/Rouji/single_php_filehost/master/index.php
	chown -R apache:apache /var/www/html/0x0
	printf '<?php echo PHP_VERSION . " " . php_ini_loaded_file() . "\\n";' >/var/www/html/which-php.php
	curl -fsSL -o /tmp/piwigo.zip \
		https://github.com/Piwigo/Piwigo/archive/refs/tags/16.5.0.zip
	rm -rf /tmp/piwigo-src
	unzip -q -o /tmp/piwigo.zip -d /tmp/piwigo-src
	mkdir -p /var/www/piwigo
	cp -a /tmp/piwigo-src/*/. /var/www/piwigo/
	chown -R apache:apache /var/www/piwigo
	printf 'Alias /piwigo /var/www/piwigo\n<Directory /var/www/piwigo>\n  Require all granted\n</Directory>\n' >/etc/httpd/conf.d/zz-probe-piwigo.conf
	echo '=== php handler files of Apache ==='
	ls -l /etc/httpd/conf.d/php*.conf
	httpd -t
	systemctl enable httpd
	systemctl restart httpd
	echo '=== which PHP serves .php files in Apache ==='
	curl -fsS http://127.0.0.1/which-php.php
	echo '=== Piwigo 16.5.0: syntax check of all files with php74 ==='
	bad="$(find /var/www/piwigo -name '*.php' -print0 |
		xargs -0 -n 1 -P 8 "$php74" -l 2>&1 | grep -v '^No syntax errors' || true)"
	if [ -n "$bad" ]; then
		echo "$bad" | head -n 20
		echo 'syntax problems found'
		exit 1
	fi
	echo 'no syntax errors'
	curl -s -o /tmp/piwigo-install.html \
		-w 'piwigo install.php http code: %{http_code}\n' \
		http://127.0.0.1/piwigo/install.php
	grep -o -i -E 'piwigo|php version[^<]*|missing[^<]*' /tmp/piwigo-install.html |
		sort | uniq -c | head -n 10
	echo '=== filehost: upload through Apache ==='
	echo probe >/tmp/probe.txt
	curl -fsS -F 'file=@/tmp/probe.txt' http://127.0.0.1/0x0/index.php
	ls -l /var/www/html/0x0/files
)

logs() (
	echo '=== maillog (last 80 lines) ==='
	tail -n 80 /var/log/maillog 2>&1
	echo '=== kolab logs ==='
	ls -l /var/log/kolab 2>&1
	tail -n 60 /var/log/kolab/pykolab.log 2>&1
	echo '=== dirsrv errors ==='
	tail -n 60 /var/log/dirsrv/slapd-*/errors 2>&1
	echo '=== httpd error log (last 40 lines) ==='
	tail -n 40 /var/log/httpd/error_log 2>&1
	echo '=== journal (last 150 lines) ==='
	journalctl --no-pager -n 150 2>&1
	true
)

stage repositories repos
stage host-setup host_setup
stage php-stream php_stream
stage packages packages
stage versions versions
stage php-check php_check
stage network network
stage mariadb mariadb
stage setup-kolab setup_kolab
stage services services
stage snapshot-after-setup-kolab snapshot after-setup-kolab
stage kolab-facts kolab_facts
stage kolab-static kolab_static
stage role-settings role_settings
stage snapshot-after-role-settings snapshot after-role-settings
stage role-diff role_diff
stage apps apps
stage logs logs

echo
echo '##### SUMMARY'
if [ "${#failed[@]}" -eq 0 ]; then
	echo 'all stages ok'
else
	printf 'failed stage: %s\n' "${failed[@]}"
	exit 1
fi
