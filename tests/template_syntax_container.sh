#!/usr/bin/env bash
# Render the templates of the role that are programs or configuration files of
# a language with its own checker (tests/render_templates.py) and let that
# checker read the result: php -l for the PHP files and bash -n for the shell
# scripts. Run it in a container of the role's base image from the root of the
# repository; nothing of the role is deployed.
set -uo pipefail

dnf -y install php-cli python3.12 python3.12-pip >/dev/null
python3.12 -m pip install --quiet jinja2 pyyaml

out=/tmp/rendered
php_files=(poweradmin/settings.php)
shell_files=(
	dyndns/dyndns-sync.sh
	dyndns/dynamic_dns_client.sh
	wireguard/nat-routing.sh
)

names=()
for name in "${php_files[@]}" "${shell_files[@]}"; do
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

printf '%s\n' '<?php' "\$a = ;" >/tmp/broken.php
printf '%s\n' 'if then fi done' >/tmp/broken.sh
control "php -l" php -l /tmp/broken.php
control "bash -n" bash -n /tmp/broken.sh
exit "${status}"
