#!/bin/bash
# Installs the Go programs of files/go/requirements.txt with "go install", into
# /usr/local/bin, and removes the older binaries of each one: /usr/bin/<program>
# and /root/go/bin/<program>. Go fetches the module through its module proxy and
# checks it against the checksum database, so no archive and no repository URL
# is used here. A program that has the wanted version already is not built
# again.
#
# No package is installed or removed here: golang is in files/dnf/controller.txt
# (installed before this script runs) and the RPM that a program replaces is in
# files/dnf/removed.txt (removed by tasks/os/packages.yml).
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

set_go_environment() {
	export GOPATH="${GOPATH:-/root/go}"
	export GOMODCACHE="${GOMODCACHE:-${GOPATH}/pkg/mod}"
	export GOCACHE="${GOCACHE:-/root/.cache/go-build}"
	export GOBIN="${GOBIN:-${GOPATH}/bin}"
	mkdir -p "${GOMODCACHE}" "${GOCACHE}" "${GOBIN}"
}

check_go() {
	local minor
	set_go_environment
	command -v go >/dev/null 2>&1 || die 'go is not installed (golang is in files/dnf/controller.txt)'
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
	local package="" extra="" spec version program dest
	local wanted current changed=false old
	read -r spec extra <<<"$1"
	[[ "${spec}" =~ ^[A-Za-z0-9._/-]+(@[A-Za-z0-9._+-]+)?$ ]] || die "bad entry: ${spec}"
	package="${spec%%@*}"
	version="latest"
	[[ "${spec}" == *@* ]] && version="${spec#*@}"
	[[ "${version}" == latest || "${version}" =~ ^v[0-9][0-9A-Za-z.+-]*$ ]] ||
		die "bad version of ${package}: ${version}"
	[ -z "${extra}" ] || die "too many fields for ${package}"
	# The program is named by the last part of the path, without a version
	# suffix such as /v5
	program="$(printf '%s\n' "${package}" | sed -E 's#/v[0-9]+$##; s#.*/##')"
	dest="${bindir}/${program}"

	check_go
	work="$(mktemp -d)"
	# The build goes to the work folder, not to /root/go; -modcacherw lets rm
	# delete the module cache
	export GOPATH="${work}/gopath" \
		GOMODCACHE="${work}/gopath/pkg/mod" \
		GOCACHE="${work}/cache" \
		GOBIN="${work}/bin" \
		GOFLAGS=-modcacherw
	wanted="$(module_version "${package}" "${version}")" || die "no module found for ${package}@${version}"

	current=""
	if [ -x "${dest}" ]; then
		current="$(go version -m "${dest}" 2>/dev/null | awk '$1 == "mod" {print $3; exit}' || true)"
	fi
	if [ -z "${current}" ] || [ "${current}" != "${wanted}" ]; then
		go install "${package}@${wanted}" || die "go install ${package}@${wanted} failed"
		[ -x "${GOBIN}/${program}" ] || die "${package} did not build a program called ${program}"
	fi

	# The older binaries go after the build, so that a failed build leaves the
	# program that the machine has; nothing stays that a PATH or a script could
	# find before the new one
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
