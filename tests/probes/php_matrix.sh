#!/usr/bin/env bash
# PHP matrix probe. It runs inside the systemd AlmaLinux 8 container of
# .github/workflows/probe-php-matrix.yml, once for each PHP module stream
# (PHP_STREAM, for example remi-8.3), and answers one question: which Kolab 16
# parts work on that PHP? Stages: repositories, the PHP stream and whether
# kolab resolves for it, the packages, the rebuild of the PHP extensions
# (php-kolabformat and php-kolab, with swig 4.1 for PHP 8), a call of the
# extensions, MariaDB, setup-kolab, and HTTP requests to the Kolab web
# applications with the error logs. Every stage is logged and a failed stage
# does not stop the later ones. The last lines (##### RESULT) are one row of
# the matrix. All passwords are test dummies. Not covered: a login with a
# user, mail delivery and the other services of the role.
set -uo pipefail

fqdn=mail.example.test
domain=example.test
mysql_root_pw=ProbeMysqlRoot1
ldap_admin_pw=ProbeLdapAdmin1
php_stream="${PHP_STREAM:-remi-8.2}"
php_series="${php_stream#remi-}"
build_dir=/var/cache/probe-build
notes=/tmp/matrix
failed=()

mkdir -p "${notes}"

# A value for the row of the matrix; the stages are subshells, so it is a file
note() {
	printf '%s' "$2" >"${notes}/$1"
}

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
	note "stage-${name}" "$rc"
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
	getenforce || true
)

php_resolve() (
	set -u
	dnf -y module reset php
	dnf -y module enable "php:${php_stream}"
	dnf module list --enabled
	dnf --assumeno install kolab >/tmp/dry-run.out 2>&1
	if grep -q -e 'Problem' -e 'Error:' /tmp/dry-run.out; then
		echo "php:${php_stream}: kolab does NOT resolve"
		grep -A14 'Problem' /tmp/dry-run.out | head -n 60
		note resolve no
		exit 1
	fi
	echo "php:${php_stream}: kolab resolves"
	note resolve yes
)

packages() (
	set -u
	dnf -y install --setopt=strict=0 --skip-broken kolab roundcubemail \
		php-kolabformat libkolabxml libkolab php-kolab mariadb-server \
		mariadb httpd mod_ssl mod_ldap php-fpm php-cli php-mysqlnd \
		php-ldap php-intl php-mbstring php-xml php-gd php-zip \
		php-pecl-memcache memcached redis postfix cyrus-sasl-ldap \
		openldap-clients bind-utils python3-pyyaml
	rpm -qa | grep -i -e '^kolab' -e '^roundcube' -e '^php-' -e '^libkolab' \
		-e '^pykolab' -e '^iRony' -e '^syncroton' | sort
	php -v | head -n 1
	note php "$(php -r 'echo PHP_VERSION;')"
	rpm -q kolab roundcubemail
)

ext_loaded() {
	php -r 'exit(extension_loaded("kolabformat") && extension_loaded("kolabcalendaring") && extension_loaded("kolabobject") && extension_loaded("kolabshared") ? 0 : 1);'
}

# The Kolab repository builds both extensions for PHP 7.2. The source
# packages are built again here for the enabled PHP, as
# tasks/kolab/php_kolabformat.yml does; PHP 8 needs swig 4.1.
rebuild() (
	set -eu
	if ext_loaded; then
		echo 'both extensions load, no rebuild needed'
		note rebuilt not-needed
		exit 0
	fi
	php -m | grep -i kolab || echo 'no Kolab extension in the enabled PHP'
	case "${php_series}" in
	7.*) ;;
	*)
		dnf -y module enable swig:4.1
		;;
	esac
	dnf -y install --setopt=strict=0 rpm-build dnf-plugins-core php-devel \
		gcc-c++ cmake make swig
	dnf -q repolist --all | awk '{print $1}' | grep 'source$' |
		while read -r repo; do
			dnf config-manager --set-enabled "${repo}"
		done
	swig -version | sed -n 's/^SWIG Version/swig/p'
	mkdir -p "${build_dir}"
	top="${build_dir}/top-${php_series}"
	for pkg in libkolabxml libkolab; do
		echo "=== ${pkg} ==="
		dnf download --source "${pkg}" --destdir "${build_dir}"
		# shellcheck disable=SC2012
		srpm="$(ls -t "${build_dir}/${pkg}"-[0-9]*.src.rpm | head -n 1)"
		dnf -y builddep "${srpm}"
		timeout 1500 rpmbuild --rebuild --define "_topdir ${top}" "${srpm}"
		# shellcheck disable=SC2012
		# shellcheck disable=SC2010
		rpms="$(ls "${top}"/RPMS/*/*.rpm | grep -v -e debuginfo -e debugsource)"
		echo "${rpms}"
		# shellcheck disable=SC2086
		dnf -y --nogpgcheck --allowerasing install ${rpms}
	done
	ext_loaded
	note rebuilt yes
)

# Writes and reads back a Kolab event with the extension
ext_call() (
	php -m | grep -i kolab
	# shellcheck disable=SC2016
	php -r '
@include_once "kolabformat.php";
if (!extension_loaded("kolabformat")) { echo "kolabformat is not loaded\n"; exit(2); }
$e = new Event();
$e->setSummary("probe");
$xml = kolabformat::writeEvent($e, "3.0");
echo "xml bytes: " . strlen($xml) . "\n";
$r = kolabformat::readEvent($xml, false);
echo "summary read back: " . $r->summary() . "\n";
exit($r->summary() === "probe" ? 0 : 3);
'
)

mariadb() (
	set -eu
	systemctl enable --now mariadb
	mysql -e "CREATE USER IF NOT EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '${mysql_root_pw}'; GRANT ALL ON *.* TO 'root'@'127.0.0.1' WITH GRANT OPTION; ALTER USER 'root'@'localhost' IDENTIFIED BY '${mysql_root_pw}'; FLUSH PRIVILEGES;"
	mysql -h 127.0.0.1 -uroot -p"${mysql_root_pw}" -e 'SELECT VERSION()'
)

setup_kolab() (
	rc=0
	timeout 1500 setup-kolab --default --timezone=Europe/Zurich \
		--mysqlserver=existing --mysqlhost=127.0.0.1 \
		--mysqlrootpw="${mysql_root_pw}" \
		--directory-manager-pwd="${ldap_admin_pw}" \
		--fqdn="${fqdn}" --domain="${domain}" \
		>/tmp/setup-kolab.out 2>&1 || rc=$?
	tail -n 120 /tmp/setup-kolab.out
	echo "setup-kolab rc=${rc}"
	[ "$rc" -eq 0 ]
)

services() (
	for unit in mariadb postfix cyrus-imapd kolabd kolab-saslauthd wallace \
		httpd php-fpm memcached; do
		echo "${unit}: $(systemctl is-active "${unit}" 2>&1)"
	done
	systemctl list-units 'dirsrv@*' --no-legend --no-pager
	systemctl --failed --no-legend --no-pager
	true
)

# One request to a web application of Kolab, with the first PHP errors in the
# answer. Without a login the answer is the login page or a 401.
web_request() {
	local label="$1" path="$2" code size
	code="$(curl -sk -o /tmp/web.out -w '%{http_code}' \
		--resolve "${fqdn}:443:127.0.0.1" "https://${fqdn}${path}")" ||
		code=curl-failed
	size="$(wc -c </tmp/web.out)"
	echo "web ${label} ${path}: http=${code} bytes=${size}"
	grep -i -m4 -e 'Fatal error' -e 'Uncaught' -e 'Parse error' \
		-e 'Smarty' -e 'Deprecated:' -e 'Warning:' /tmp/web.out || true
	note "web-${label}" "${code}"
}

web() (
	web_request roundcube /roundcubemail/
	web_request webadmin /kolab-webadmin/
	web_request irony /iRony/
	web_request activesync /Microsoft-Server-ActiveSync
	web_request chwala /chwala/
	web_request freebusy /freebusy/probe@${domain}.ifb
	web_request caldav /.well-known/caldav
	web_request carddav /.well-known/carddav
	true
)

web_logs() (
	echo '=== PHP and web server error logs (last 40 lines of each) ==='
	for f in /var/log/httpd/error_log /var/log/httpd/ssl_error_log \
		/var/log/php-fpm/*.log /var/log/roundcubemail/errors* \
		/var/log/iRony/* /var/log/syncroton/* /var/log/kolab-webadmin/*; do
		if [ -s "$f" ]; then
			echo "== ${f}"
			tail -n 40 "$f"
		fi
	done
	echo '=== PHP errors in all of them ==='
	grep -h -i -e 'PHP Fatal' -e 'Uncaught' -e 'PHP Parse' \
		/var/log/httpd/*error_log /var/log/php-fpm/*.log \
		/var/log/roundcubemail/errors* 2>/dev/null | sort | uniq -c |
		sort -rn | head -n 25
	true
)

result_row() {
	local key value row=''
	for key in resolve php rebuilt stage-ext_call stage-setup_kolab \
		web-roundcube web-webadmin web-irony web-activesync web-chwala \
		web-freebusy web-caldav web-carddav; do
		value="$(cat "${notes}/${key}" 2>/dev/null || echo '-')"
		row="${row} ${key}=${value}"
	done
	echo "##### RESULT: stream=${php_stream}${row}"
}

echo "PHP stream under test: ${php_stream}"
stage repos repos
stage host-setup host_setup
stage php-stream php_resolve
stage packages packages
stage rebuild rebuild
stage ext_call ext_call
stage mariadb mariadb
stage setup_kolab setup_kolab
stage services services
stage web web
stage web-logs web_logs

echo
if [ "${#failed[@]}" -gt 0 ]; then
	echo "failed stages: ${failed[*]}"
fi
result_row
