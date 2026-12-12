#!/usr/bin/env bash
# Applies the four ported patches of the old KolabScripts (files/kolab/patches,
# mounted at /patches) to the packages of Kolab 16 for AlmaLinux 8. It runs in
# a new almalinux:8 container (.github/workflows/kolab-patches.yml): the RPMs
# are only unpacked, nothing of Kolab is installed or set up. Every patch gets a
# dry run first (a failed hunk is shown with the patch and the source around
# it), then it is applied for real, then a reverse dry run proves that the
# Ansible module recognises the patch as applied. A few checks look for the
# functions that the patches call, and the changed PHP and Python files get a
# syntax check. It prints RESULT <patch>: APPLIES or REJECTED and exits 1 when
# anything fails.
set -u
failed=0

dnf -y -q install dnf-plugins-core cpio curl patch python3 >/dev/null
if ! dnf -y -q install php-cli >/dev/null 2>&1; then
	echo 'php-cli is not available, the PHP files get no syntax check'
fi
mirror=https://mirror.apheleia-it.ch/repos/Kolab:/16
rpm --import "${mirror}/key.asc"
dnf -y -q install "${mirror}/kolab-16-for-el8.rpm" >/dev/null

work=$(mktemp -d)
cd "${work}" || exit 1
echo '##### packages'
dnf -q repoquery 'kolab-webadmin*' 'roundcubemail-plugin-libkolab*' \
	'pykolab*' 'kolab-cli*' --latest-limit 1
dnf -q download kolab-webadmin roundcubemail-plugin-libkolab pykolab \
	kolab-cli 2>&1 | tail -n 4
rpm -qp --qf '%{NAME}-%{VERSION}-%{RELEASE}\n' ./*.rpm
mkdir root
for package in ./*.rpm; do
	rpm2cpio "${package}" |
		(cd root && cpio -id --quiet --no-absolute-filenames)
done

webadmin="${work}/root/usr/share/kolab-webadmin"
roundcube="${work}/root/usr/share/roundcubemail"
pykolab_dir=$(find root -type d -name pykolab -path '*-packages/*' | head -n 1)
echo "pykolab directory: ${pykolab_dir:-not found}"
site="${work}/$(dirname "${pykolab_dir:-missing/pykolab}")"

show_failed() {
	dir=$1
	out=$2
	file=''
	while IFS= read -r line; do
		if [[ ${line} == 'checking file '* ]]; then
			file=${line#checking file }
		elif [[ ${line} == 'Hunk #'*' FAILED at '* ]]; then
			n=${line##* }
			n=${n%.}
			from=$((n > 30 ? n - 30 : 1))
			echo "=== source ${file} lines ${from}-$((n + 60))"
			awk -v s="${from}" -v e="$((n + 60))" \
				'NR >= s && NR <= e {print NR ": " $0}' "${dir}/${file}"
		fi
	done <<<"${out}"
}

apply() {
	name=$1
	dir=$2
	patch_file=/patches/${name}
	echo "##### ${name}"
	if [ ! -d "${dir}" ]; then
		echo "RESULT ${name}: REJECTED (no directory ${dir})"
		failed=1
		return
	fi
	cat "${patch_file}"
	echo "=== dry run ${name}"
	if ! out=$(patch -p1 --fuzz=0 --batch --dry-run -d "${dir}" \
		-i "${patch_file}" 2>&1); then
		echo "${out}"
		show_failed "${dir}" "${out}"
		echo "RESULT ${name}: REJECTED"
		failed=1
		return
	fi
	echo "${out}"
	patch -p1 --fuzz=0 --batch -d "${dir}" -i "${patch_file}" >/dev/null
	echo "=== reverse dry run ${name}"
	if ! out=$(patch -p1 --fuzz=0 --batch --dry-run --reverse -d "${dir}" \
		-i "${patch_file}" 2>&1); then
		echo "${out}"
		echo "RESULT ${name}: REJECTED (not recognised as applied)"
		failed=1
		return
	fi
	echo "RESULT ${name}: APPLIES"
}

check() {
	label=$1
	shift
	if out=$("$@" 2>&1); then
		echo "CHECK ok: ${label}"
	else
		echo "CHECK FAILED: ${label}"
		echo "${out}"
		failed=1
	fi
}

# The order of the role: the first two patches change the same file
apply validateAliasDomainPostfixVirtualFileBug2658.patch "${webadmin}"
apply canonification_via_uid_wap.patch "${webadmin}"
apply canonification_via_uid_roundcube.patch "${roundcube}"
apply canonification_via_uid_pykolab.patch "${site}"

echo '##### checks'
check 'api_init exists in the web admin client task' \
	grep -q 'function api_init' "${webadmin}/lib/kolab_client_task.php"
check 'list_domains exists in the web admin' \
	grep -rq 'function list_domains' "${webadmin}/lib"
check 'auth_instance exists in the web admin' \
	grep -q 'function auth_instance' "${webadmin}/lib/Auth.php"
check 'domain_root_dn exists in Roundcube' \
	grep -rq 'function domain_root_dn' "${roundcube}"
check 'authenticate exists in the wap_client of pykolab' \
	grep -q '^def authenticate' "${site}/pykolab/wap_client/__init__.py"
check 'request exists in the wap_client of pykolab' \
	grep -q '^def request' "${site}/pykolab/wap_client/__init__.py"
if command -v php >/dev/null; then
	for file in lib/Auth.php lib/api/kolab_api_service_form_value.php \
		lib/api/kolab_api_service_user.php lib/kolab_client_task.php \
		lib/locale/de_DE.php lib/locale/en_US.php; do
		check "php -l ${file}" php -l "${webadmin}/${file}"
	done
	check 'php -l kolab_ldap.php' \
		php -l "${roundcube}/plugins/libkolab/lib/kolab_ldap.php"
fi
for file in pykolab/auth/ldap/__init__.py pykolab/wap_client/__init__.py; do
	check "py_compile ${file}" python3 -m py_compile "${site}/${file}"
done

if [ "${failed}" -ne 0 ]; then
	echo 'RESULT all: REJECTED'
else
	echo 'RESULT all: APPLIES'
fi
exit "${failed}"
