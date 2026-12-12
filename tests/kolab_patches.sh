#!/usr/bin/env bash
# Dry run of the four patches of the old KolabScripts (initMultiDomain.sh)
# against the packages of Kolab 16 for AlmaLinux 8. It runs in a new
# almalinux:8 container (.github/workflows/kolab-patches.yml): the RPMs are
# only unpacked, nothing of Kolab is installed or set up, and the patches are
# applied with --dry-run, so nothing is changed. It prints RESULT <patch>:
# APPLIES, REJECTED or DOWNLOAD FAILED for every patch and always exits 0: it
# tells what the patches do, it does not gate anything yet.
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
	if patch -p1 --fuzz=0 --dry-run -d "${dir}" -i "${work}/${name}.patch"; then
		echo "RESULT ${name}: APPLIES"
	else
		echo "RESULT ${name}: REJECTED"
	fi
}

check validateAliasDomainPostfixVirtualFileBug2658 "${work}/root/usr/share/kolab-webadmin"
check canonification_via_uid_wap "${work}/root/usr/share/kolab-webadmin"
check canonification_via_uid_roundcube "${work}/root/usr/share/roundcubemail"
check canonification_via_uid_pykolab "${work}/${pykolab_dir:+$(dirname "${pykolab_dir}")}"
exit 0
