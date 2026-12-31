#!/usr/bin/env bash
# Lint what the role configures for SpamAssassin (the jobs in
# .github/workflows/spamassassin-lint.yml). Usage: spamassassin-lint.sh MODE
#   rules  the rules that tests/spamassassin_rules.yml writes with the task of
#          the role are read by spamassassin --lint
#   sieve  sievec of Cyrus compiles files/spamassassin/SpamToJunk.sieve
# Run it in a container of the role's :2 image with the repository mounted on
# /repo; nothing of the role is deployed. The packages are those of
# files/dnf/spamassassin.txt: cyrus-imapd (it has sievec) for the mode sieve,
# the others for the mode rules.
set -uo pipefail
mode="${1:?usage: spamassassin-lint.sh rules|sieve}"
cd /repo || exit 1

# The repositories are set up in the image (the :2 image of the role); this
# test adds none. The packages come from AppStream, EPEL and the Kolab
# repository; the metadata of the other repositories of the image is large and
# no package here needs it.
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
rules) mapfile -t packages < <(grep -v -e '^#' -e '^cyrus-imapd$' files/dnf/spamassassin.txt) ;;
sieve) mapfile -t packages < <(grep -x 'cyrus-imapd' files/dnf/spamassassin.txt) ;;
*)
	echo "##### FAILED: unknown mode ${mode}"
	exit 2
	;;
esac
if [[ "${#packages[@]}" -eq 0 ]]; then
	echo "##### FAILED: no package of files/dnf/spamassassin.txt for ${mode}"
	exit 1
fi
# Every step says what it does before it starts, so that a run never looks
# stalled: the log shows the step in progress, not a silent gap
step() {
	echo "##### step: $* ($(date +%T))"
}

# Runs a command and prints a line every 10 seconds while it runs: dnf prints
# no progress when its output is not a terminal, and a silent download looks
# like a stalled job
heartbeat() {
	local begin ticker status_of_command
	begin="$(date +%s)"
	(
		while sleep 10; do
			echo "##### heartbeat: still running after $(($(date +%s) - begin)) s: $*"
		done
	) &
	ticker=$!
	"$@"
	status_of_command=$?
	kill "${ticker}" 2>/dev/null
	wait "${ticker}" 2>/dev/null
	return "${status_of_command}"
}

echo "##### mode: ${mode}"
echo "##### packages: ${packages[*]}"
echo "##### image: $(. /etc/os-release && echo "${PRETTY_NAME}")"
step "install ${packages[*]} with dnf (repositories of the image, the large ones skipped)"
start="$(date +%s)"
heartbeat dnf -y install --refresh "${skip_repos[@]}" "${packages[@]}"
echo "##### dnf install took $(($(date +%s) - start)) s"
for package in "${packages[@]}"; do
	echo "##### installed: $(rpm -q "${package}")"
done

status=0
check() {
	local what="$1"
	shift
	echo "##### run: $*"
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
	echo "##### run: $*"
	if "$@" >/tmp/control.log 2>&1; then
		echo "##### FAILED: the checker accepted a broken file: ${what}"
		status=1
	else
		echo "control: refused: ${what}"
		sed 's/^/  the checker said: /' /tmp/control.log
	fi
}

if [[ "${mode}" == rules ]]; then
	step "lint the rules that tests/spamassassin_rules.yml writes with spamassassin --lint"
	check "the rules, linted by spamassassin" \
		ansible-playbook -i case_container, -c local \
		-e ansible_python_interpreter=/usr/bin/python3.12 \
		tests/spamassassin_rules.yml
else
	# The package may keep sievec outside of PATH
	sievec="$(command -v sievec || echo /usr/lib/cyrus-imapd/sievec)"
	echo "##### compiler: ${sievec}"
	out=/tmp/sieve
	mkdir -p "${out}"
	step "compile files/spamassassin/SpamToJunk.sieve ($(wc -l <files/spamassassin/SpamToJunk.sieve) lines)"
	check "sievec files/spamassassin/SpamToJunk.sieve" \
		"${sievec}" files/spamassassin/SpamToJunk.sieve "${out}/SpamToJunk.svbin"
	step "control: a broken script must be refused"
	printf 'if header :contains "Subject" "x" {\n' >"${out}/broken.sieve"
	control "a broken sieve script" \
		"${sievec}" "${out}/broken.sieve" "${out}/broken.svbin"
fi

if [[ "${status}" -eq 0 ]]; then
	step "done: every check passed"
else
	step "done: a check FAILED"
fi
exit "${status}"
