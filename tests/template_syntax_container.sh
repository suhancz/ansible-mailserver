#!/usr/bin/env bash
# Render the templates of the role that are programs or configuration files of
# a language with its own checker (tests/render_templates.py) and let that
# checker read the result: php -l for the PHP files, bash -n for the shell
# scripts, py_compile for the Python script, the INI parser for the 389
# Directory Server file, pdns_server --config=check for the settings file of
# the PowerDNS authoritative server. Run it in a container of the role's base
# image from the root of the repository; nothing of the role is deployed.
set -uo pipefail

dnf -y install epel-release >/dev/null
dnf -y install php-cli python3.12 python3.12-pip pdns pdns-backend-mysql >/dev/null
python3.12 -m pip install --quiet jinja2 pyyaml

out=/tmp/rendered
php_files=(
	postfixadmin/config.local.php
	poweradmin/config.inc.php
	horde/conf.php
)
shell_files=(
	dyndns/dyndns-sync.sh
	dyndns/dynamic_dns_client.sh
	wireguard/nat-routing.sh
)
python_files=(dyndns/dynamic_dns_client.py)
ini_files=(ldap/389.dscreate.conf)
pdns_files=(pdns/ansible-mailserver.conf)

names=()
for name in "${php_files[@]}" "${shell_files[@]}" "${python_files[@]}" \
	"${ini_files[@]}" "${pdns_files[@]}"; do
	names+=("${name}.j2")
done
if ! python3.12 tests/render_templates.py templates "${out}" "${names[@]}"; then
	echo "##### FAILED: a template did not render"
	exit 1
fi

ini_check='import configparser, sys
parser = configparser.ConfigParser(interpolation=None)
with open(sys.argv[1], encoding="utf-8") as stream:
    parser.read_file(stream)
print(len(parser.sections()), "sections")'

status=0
check() {
	local what="$1"
	shift
	if "$@" >/tmp/check.log 2>&1; then
		echo "ok: ${what}"
	else
		echo "##### FAILED: ${what}"
		cat /tmp/check.log
		status=1
	fi
}
# A checker must refuse a broken file, or the checks prove nothing
control() {
	local what="$1"
	shift
	if "$@" >/dev/null 2>&1; then
		echo "##### FAILED: the checker accepted a broken file: ${what}"
		status=1
	else
		echo "control: refused: ${what}"
	fi
}

for file in "${php_files[@]}"; do
	check "php -l ${file}" php -l "${out}/${file}"
done
for file in "${shell_files[@]}"; do
	check "bash -n ${file}" bash -n "${out}/${file}"
done
for file in "${python_files[@]}"; do
	check "py_compile ${file}" python3.12 -m py_compile "${out}/${file}"
done
for file in "${ini_files[@]}"; do
	check "INI parser ${file}" python3.12 -c "${ini_check}" "${out}/${file}"
done

# The same layout as on the server: pdns.conf names the include-dir, and the
# rendered file is read from it under the name that the role gives it.
# --config=check parses both and refuses a setting that pdns does not know.
pdns_layout() {
	local dir="$1"
	mkdir -p "${dir}/pdns.d"
	printf 'include-dir=%s\n' "${dir}/pdns.d" >"${dir}/pdns.conf"
}
pdns_layout /tmp/pdns
cp "${out}/pdns/ansible-mailserver.conf" /tmp/pdns/pdns.d/99-ansible-mailserver.conf
check "pdns_server --config=check" pdns_server --config=check --config-dir=/tmp/pdns

printf '%s\n' '<?php' "\$a = ;" >/tmp/broken.php
printf '%s\n' 'if then fi done' >/tmp/broken.sh
printf '%s\n' 'def f(:' >/tmp/broken.py
printf '%s\n' 'key without a section' >/tmp/broken.ini
pdns_layout /tmp/pdns-broken
printf '%s\n' 'no-such-setting=1' >/tmp/pdns-broken/pdns.d/99-ansible-mailserver.conf
control "php -l" php -l /tmp/broken.php
control "bash -n" bash -n /tmp/broken.sh
control "py_compile" python3.12 -m py_compile /tmp/broken.py
control "INI parser" python3.12 -c "${ini_check}" /tmp/broken.ini
control "pdns_server --config=check" pdns_server --config=check --config-dir=/tmp/pdns-broken
exit "${status}"
