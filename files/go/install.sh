#!/bin/bash
# Installs the Go programs of files/go/requirements.txt from the release
# archives that their projects publish on GitHub, into /usr/local/bin, and
# removes an older packaging of each one: the RPM named on its line,
# /usr/bin/<program> and /root/go/bin/<program>. The SHA-256 of an archive is
# checked against the checksum file of the same release. A program that has
# the wanted version already is not downloaded again.
#
# Usage: install.sh REQUIREMENTS_FILE
# The variable GO_REQUIREMENTS holds the text of the file instead (install.sh of
# the role sends it that way when it installs on another machine over ssh).
# Output: a line "go changed: ..." for every change, "go unchanged: ..." for a
# program that needed none. The format of the file is in its comment.
set -euo pipefail

bindir=/usr/local/bin
work=""
trap 'rm -rf "${work}"' EXIT

die() {
	echo "go install: $*" >&2
	exit 1
}

case "$(uname -m)" in
x86_64) arch=amd64 ;;
aarch64) arch=arm64 ;;
*) die "no release archive for $(uname -m)" ;;
esac

entries=()
if [ -n "${GO_REQUIREMENTS:-}" ]; then
	mapfile -t entries < <(printf '%s\n' "${GO_REQUIREMENTS//|/$'\n'}" | grep -E '^[A-Za-z0-9]' || true)
else
	[ -f "${1:-}" ] || die 'usage: install.sh REQUIREMENTS_FILE'
	mapfile -t entries < <(grep -E '^[A-Za-z0-9]' "$1" || true)
fi
[ "${#entries[@]}" -gt 0 ] || die 'no entry in the requirements'

install_program() {
	local repo="" version="" old_package="" extra=""
	local program dest url tag changed=false current old asset base
	read -r repo version old_package extra <<<"$1"
	version="${version:-latest}"
	[[ "${repo}" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]] || die "bad repository: ${repo}"
	[[ "${version}" == latest || "${version}" =~ ^v[0-9][0-9A-Za-z.+-]*$ ]] ||
		die "bad version of ${repo}: ${version}"
	[[ "${old_package}" =~ ^[A-Za-z0-9._+-]*$ ]] || die "bad package name: ${old_package}"
	[ -z "${extra}" ] || die "too many fields for ${repo}"
	program="${repo##*/}"
	dest="${bindir}/${program}"

	if [ "${version}" = latest ]; then
		url="$(curl -fsSL --retry 3 -o /dev/null -w '%{url_effective}' "https://github.com/${repo}/releases/latest")"
		tag="${url##*/}"
	else
		tag="${version}"
	fi
	[[ "${tag}" =~ ^v[0-9][0-9A-Za-z.+-]*$ ]] || die "no release found for ${repo}"

	# The older packaging goes first, so that nothing is left that a PATH or a
	# script could still find
	if [ -n "${old_package}" ] && rpm -q "${old_package}" >/dev/null 2>&1; then
		dnf -y remove "${old_package}"
		echo "go changed: removed the package ${old_package}"
		changed=true
	fi
	for old in "/usr/bin/${program}" "/root/go/bin/${program}"; do
		if [ -e "${old}" ]; then
			rm -f "${old}"
			echo "go changed: removed ${old}"
			changed=true
		fi
	done

	current=""
	if [ -x "${dest}" ]; then
		current="$("${dest}" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1 || true)"
	fi
	if [ -n "${current}" ] && [ "${current}" = "${tag#v}" ]; then
		[ "${changed}" = true ] || echo "go unchanged: ${program} ${tag}"
		return 0
	fi

	work="$(mktemp -d)"
	asset="${program}_${tag}_linux_${arch}.tar.gz"
	base="https://github.com/${repo}/releases/download/${tag}"
	curl -fsSL --retry 3 -o "${work}/${asset}" "${base}/${asset}"
	curl -fsSL --retry 3 -o "${work}/checksums.txt" "${base}/${program}_${tag}_checksums.txt"
	(
		cd "${work}"
		grep -F "  ${asset}" checksums.txt | sha256sum -c - >/dev/null ||
			die "the SHA-256 of ${asset} does not match"
		tar -xzf "${asset}" "${program}"
	)
	install -m 0755 -o root -g root "${work}/${program}" "${dest}.new"
	mv -f "${dest}.new" "${dest}"
	rm -rf "${work}"
	work=""
	echo "go changed: installed ${program} ${tag} as ${dest} (before: ${current:-none})"
}

for entry in "${entries[@]}"; do
	install_program "${entry}"
done
