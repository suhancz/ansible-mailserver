#!/usr/bin/env bash
# Dry run of the four patches of the old KolabScripts (initMultiDomain.sh)
# against the packages of Kolab 16 for AlmaLinux 8. It runs in a new
# almalinux:8 container (.github/workflows/kolab-patches.yml): the RPMs are
# only unpacked, nothing of Kolab is installed or set up, and the patches are
# applied with --dry-run, so nothing is changed. It prints RESULT <patch>:
# APPLIES, REJECTED or DOWNLOAD FAILED for every patch, and for a rejected one
# the patch and the source around every failed hunk, so that the hunk can be
# ported by hand. It always exits 0: it tells what the patches do, it does not
# gate anything yet.
set -u

dnf -y -q install dnf-plugins-core cpio curl patch >/dev/null
mirror=https://mirror.apheleia-it.ch/repos/Kolab:/16
rpm --import "${mirror}/key.asc"
dnf -y -q install "${mirror}/kolab-16-for-el8.rpm" >/dev/null

work=$(mktemp -d)
cd "${work}" || exit 1
echo '##### packages'
dnf -q repoquery 'kolab-webadmin*' 'roundcubemail-plugin-libkolab*' \
	'pykolab*' --latest-limit 1
echo '##### packages with pykolab/wap_client'
dnf -q repoquery --whatprovides '*/wap_client/__init__.py' || true
dnf -q download kolab-webadmin roundcubemail-plugin-libkolab pykolab 2>&1 |
	tail -n 3
rpm -qp --qf '%{NAME}-%{VERSION}-%{RELEASE}\n' ./*.rpm
mkdir root
for package in ./*.rpm; do
	rpm2cpio "${package}" |
		(cd root && cpio -id --quiet --no-absolute-filenames)
done

pykolab_dir=$(find root -type d -name pykolab -path '*-packages/*' | head -n 1)
echo "pykolab directory: ${pykolab_dir:-not found}"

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

base=https://raw.githubusercontent.com/tpokorra/KolabScripts/Kolab16/kolab/patches
check() {
	name=$1
	dir=$2
	echo "##### ${name}"
	if [ ! -d "${dir}" ]; then
		echo "RESULT ${name}: REJECTED (no directory ${dir})"
		return
	fi
	if ! curl -fsSL -o "${name}.patch" "${base}/${name}.patch"; then
		echo "RESULT ${name}: DOWNLOAD FAILED"
		return
	fi
	echo "=== patch ${name}"
	cat "${name}.patch"
	echo "=== dry run ${name}"
	if out=$(patch -p1 --fuzz=0 --batch --dry-run -d "${dir}" \
		-i "${work}/${name}.patch" 2>&1); then
		echo "${out}"
		echo "RESULT ${name}: APPLIES"
	else
		echo "${out}"
		show_failed "${dir}" "${out}"
		echo "RESULT ${name}: REJECTED"
	fi
}

check validateAliasDomainPostfixVirtualFileBug2658 "${work}/root/usr/share/kolab-webadmin"
check canonification_via_uid_wap "${work}/root/usr/share/kolab-webadmin"
check canonification_via_uid_roundcube "${work}/root/usr/share/roundcubemail"
check canonification_via_uid_pykolab "${work}/${pykolab_dir:+$(dirname "${pykolab_dir}")}"
exit 0
