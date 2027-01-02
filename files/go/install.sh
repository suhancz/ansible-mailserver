#!/bin/bash
# Installs the Go programs of files/go/requirements.txt with "go install", into
# /usr/local/bin, and removes an older packaging of each one: the RPM named on
# its line, /usr/bin/<program> and /root/go/bin/<program>. Go fetches the
# module through its module proxy and checks it against the checksum database,
# so no archive and no repository URL is used here. A program that has the
# wanted version already is not built again.
#
# Usage: install.sh REQUIREMENTS_FILE
# The variable GO_REQUIREMENTS holds the text of the file instead (install.sh of
# the role sends it that way when it installs on another machine over ssh).
# Go itself (the golang package) is installed when the machine has none.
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

ensure_go() {
	local minor
	if ! command -v go >/dev/null 2>&1; then
		dnf -y install golang
		echo "go changed: installed the package golang"
	fi
	# Go 1.21 or newer loads the toolchain that a module asks for (lego needs
	# 1.25); an older one cannot
	minor="$(go env GOVERSION | sed -E 's/^go1\.([0-9]+).*/\1/')"
	[[ "${minor}" =~ ^[0-9]+$ ]] && [ "${minor}" -ge 21 ] ||
		die "Go 1.21 or newer is needed, this is $(go env GOVERSION)"
}

entries=()
if [ -n "${GO_REQUIREMENTS:-}" ]; then
	mapfile -t entries < <(printf '%s\n' "${GO_REQUIREMENTS//|/$'\n'}" | grep -E '^[A-Za-z0-9]' || true)
else
	[ -f "${1:-}" ] || die 'usage: install.sh REQUIREMENTS_FILE'
	mapfile -t entries < <(grep -E '^[A-Za-z0-9]' "$1" || true)
fi
[ "${#entries[@]}" -gt 0 ] || die 'no entry in the requirements'

# The module that holds a package: the longest leading part of the path that
# is a module ("github.com/go-acme/lego/v5/cmd/lego" -> ".../lego/v5")
module_version() {
	local path="$1" version="$2" found
	while [[ "${path}" == */* ]]; do
		if found="$(go list -m -f '{{.Version}}' "${path}@${version}" 2>/dev/null)"; then
			echo "${found}"
			return 0
		fi
		path="${path%/*}"
	done
	return 1
}

install_program() {
	local package="" old_package="" extra="" spec version program dest
	local wanted current changed=false old
	read -r spec old_package extra <<<"$1"
	[[ "${spec}" =~ ^[A-Za-z0-9._/-]+(@[A-Za-z0-9._+-]+)?$ ]] || die "bad entry: ${spec}"
	package="${spec%%@*}"
	version="latest"
	[[ "${spec}" == *@* ]] && version="${spec#*@}"
	[[ "${version}" == latest || "${version}" =~ ^v[0-9][0-9A-Za-z.+-]*$ ]] ||
		die "bad version of ${package}: ${version}"
	[[ "${old_package}" =~ ^[A-Za-z0-9._+-]*$ ]] || die "bad package name: ${old_package}"
	[ -z "${extra}" ] || die "too many fields for ${package}"
	# The program is named by the last part of the path, without a version
	# suffix such as /v5
	program="$(printf '%s\n' "${package}" | sed -E 's#/v[0-9]+$##; s#.*/##')"
	dest="${bindir}/${program}"

	ensure_go
	work="$(mktemp -d)"
	# The build goes to the work folder, not to /root/go; -modcacherw lets rm
	# delete the module cache
	export GOPATH="${work}/gopath" GOCACHE="${work}/cache" GOBIN="${work}/bin" GOFLAGS=-modcacherw
	wanted="$(module_version "${package}" "${version}")" || die "no module found for ${package}@${version}"

	current=""
	if [ -x "${dest}" ]; then
		current="$(go version -m "${dest}" 2>/dev/null | awk '$1 == "mod" {print $3; exit}' || true)"
	fi
	if [ -z "${current}" ] || [ "${current}" != "${wanted}" ]; then
		go install "${package}@${wanted}" || die "go install ${package}@${wanted} failed"
		[ -x "${GOBIN}/${program}" ] || die "${package} did not build a program called ${program}"
	fi

	# The older packaging goes after the build, so that a failed build leaves
	# the program that the machine has; nothing stays that a PATH or a script
	# could find before the new one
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

	if [ -x "${GOBIN}/${program}" ]; then
		install -m 0755 -o root -g root "${GOBIN}/${program}" "${dest}.new"
		mv -f "${dest}.new" "${dest}"
		echo "go changed: installed ${program} ${wanted} as ${dest} (before: ${current:-none})"
	elif [ "${changed}" != true ]; then
		echo "go unchanged: ${program} ${wanted}"
	fi
	rm -rf "${work}"
	work=""
}

for entry in "${entries[@]}"; do
	install_program "${entry}"
done
