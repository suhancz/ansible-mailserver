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
ini() {
	python3.12 -c 'import configparser, sys
parser = configparser.ConfigParser(interpolation=None)
with open(sys.argv[1], encoding="utf-8") as stream:
    parser.read_file(stream)
print(len(parser.sections()), "sections")' "$1"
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
	check "INI parser ${file}" ini "${out}/${file}"
done

# Controls: a broken file must fail each checker, or the checks above prove
# nothing
printf '<?php\n$a = ;\n' >/tmp/broken.php
printf 'if then fi done\n' >/tmp/broken.sh
printf 'def f(:\n' >/tmp/broken.py
printf 'key without a section\n' >/tmp/broken.ini
for control in "php -l /tmp/broken.php" "bash -n /tmp/broken.sh" \
	"python3.12 -m py_compile /tmp/broken.py" "ini /tmp/broken.ini"; do
	# shellcheck disable=SC2086
	if ${control} >/dev/null 2>&1; then
		echo "##### FAILED: the checker accepted a broken file: ${control}"
		status=1
	else
		echo "control: refused: ${control}"
	fi
done
exit "${status}"
