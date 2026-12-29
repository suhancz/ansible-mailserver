#!/usr/bin/env bash
# Render the templates of the role that are programs or configuration files of
# a language with its own checker (tests/render_templates.py) and let that
# checker read the result: php -l for the PHP files, bash -n for the shell
# scripts, py_compile for the Python script, the INI parser for the 389
# Directory Server file. Run it in a container of the role's base image from
# the root of the repository; nothing of the role is deployed.
set -uo pipefail

dnf -y install php-cli python3.12 python3.12-pip >/dev/null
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

names=()
for name in "${php_files[@]}" "${shell_files[@]}" "${python_files[@]}" \
	"${ini_files[@]}"; do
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

printf '%s\n' '<?php' "\$a = ;" >/tmp/broken.php
printf '%s\n' 'if then fi done' >/tmp/broken.sh
printf '%s\n' 'def f(:' >/tmp/broken.py
printf '%s\n' 'key without a section' >/tmp/broken.ini
control "php -l" php -l /tmp/broken.php
control "bash -n" bash -n /tmp/broken.sh
control "py_compile" python3.12 -m py_compile /tmp/broken.py
control "INI parser" python3.12 -c "${ini_check}" /tmp/broken.ini
exit "${status}"
