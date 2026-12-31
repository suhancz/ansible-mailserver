#!/usr/bin/env bash
# Lint what the role configures for SpamAssassin (the job in
# .github/workflows/spamassassin-lint.yml). Usage: spamassassin-lint.sh MODE
#   sieve  sievec of Dovecot (Pigeonhole) compiles
#          files/spamassassin/SpamToJunk.sieve
# Run it in a container of the role's :2 image with the repository mounted on
# /repo; nothing of the role is deployed. The package is dovecot-pigeonhole
# (it has sievec), read from the requirements file files/dnf/base.txt that the
# role installs from, so that the test and the role cannot name another
# package. The rules of SpamAssassin are linted by the job spamassassin-rules
# of tests.yml.
set -uo pipefail
mode="${1:?usage: spamassassin-lint.sh sieve}"
cd /repo || exit 1

# The repositories are set up in the image (the :2 image of the role); this
# test adds none. The package comes from AppStream; the metadata of the other
# repositories of the image is large and no package here needs it.
skip_repos=(
	--disablerepo='ol8_*'
	--disablerepo='copr:*'
	--disablerepo='raven*'
	--disablerepo='elrepo*'
	--disablerepo='mongodb*'
	--disablerepo='powertools'
	--disablerepo='extras'
	--disablerepo='powerdns*'
	--disablerepo='dnsdist*'
	--disablerepo='*-source'
)
case "${mode}" in
sieve) mapfile -t packages < <(grep -x 'dovecot-pigeonhole' files/dnf/base.txt) ;;
*)
	echo "##### FAILED: unknown mode ${mode}"
	exit 2
	;;
esac
if [[ "${#packages[@]}" -eq 0 ]]; then
	echo "##### FAILED: no package of files/dnf/base.txt for ${mode}"
	exit 1
fi
start="$(date +%s)"
dnf -y install --refresh "${skip_repos[@]}" "${packages[@]}"
echo "##### dnf install took $(($(date +%s) - start)) s"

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

# The package may keep sievec outside of PATH
sievec="$(command -v sievec || echo /usr/bin/sievec)"
out=/tmp/sieve
mkdir -p "${out}"
check "sievec files/spamassassin/SpamToJunk.sieve" \
	"${sievec}" files/spamassassin/SpamToJunk.sieve "${out}/SpamToJunk.svbin"
printf 'if header :contains "Subject" "x" {\n' >"${out}/broken.sieve"
control "a broken sieve script" \
	"${sievec}" "${out}/broken.sieve" "${out}/broken.svbin"

exit "${status}"
