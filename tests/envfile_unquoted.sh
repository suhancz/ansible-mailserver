#!/bin/bash
# Runs inside an AlmaLinux 8 container with systemd (see
# .github/workflows/envfile-unquoted.yml). Tests with systemd itself how an
# EnvironmentFile reads a value without quotes in which every ASCII character
# that is not a letter or a digit has a backslash before it (the form that the
# template of the IMAP sync environment file is meant to write). A unit with
# EnvironmentFile= passes the variable to a process, which writes it to a
# file; the test compares the bytes. Every line "##### envfile: <name>: ok"
# or "...: FAILED" is a check; "info" lines only report and do not fail.
set -u
# In the C locale a character is a byte, so [[:punct:]] matches ASCII only and
# the bytes of a UTF-8 character stay together
export LC_ALL=C

failed=0
env_file=/etc/envtest.env
out_file=/run/envtest.out
marker=/tmp/envfile-pwned

escape() {
	local value="$1" out="" char i
	for ((i = 0; i < ${#value}; i++)); do
		char="${value:i:1}"
		case "${char}" in
		[[:punct:][:space:]]) out+="\\${char}" ;;
		*) out+="${char}" ;;
		esac
	done
	printf '%s' "${out}"
}

# Starts the unit with the line V=<text> in the file; sets GOT
read_back() {
	local text="$1"
	printf 'V=%s\n' "${text}" >"${env_file}"
	rm -f "${out_file}"
	systemctl start envtest.service </dev/null 2>&1 || return 1
	GOT="$(
		cat "${out_file}"
		printf x
	)"
	GOT="${GOT%x}"
}

# Arguments: kind (check, escaped or raw), name, value. A check must pass; the
# kinds escaped and raw only report. Raw writes the value without escaping.
test_value() {
	local kind="$1" name="$2" value="$3" text ok=no
	if [ "${kind}" = raw ]; then
		text="${value}"
	else
		text="$(escape "${value}")"
	fi
	GOT=""
	if read_back "${text}" && [ "${GOT}" = "${value}" ]; then
		ok=yes
	fi
	if [ "${ok}" = yes ]; then
		echo "##### envfile: ${kind}: ${name}: ok"
		return
	fi
	if [ "${kind}" = check ]; then
		echo "##### envfile: ${kind}: ${name}: FAILED"
		failed=$((failed + 1))
	else
		echo "##### envfile: ${kind}: ${name}: differs (reported only)"
	fi
	printf '    value:    %q\n    in file:  V=%s\n    systemd:  %q\n' \
		"${value}" "${text}" "${GOT-}"
}

echo "systemd: $(systemctl --version | head -n 1), package $(rpm -q systemd)"

cat >/etc/systemd/system/envtest.service <<'EOF'
[Unit]
Description=Writes the variable V of its EnvironmentFile to a file

[Service]
Type=oneshot
EnvironmentFile=/etc/envtest.env
ExecStart=/usr/bin/bash -c 'printf "%%s" "$$V" >/run/envtest.out'
EOF
systemctl daemon-reload

rm -f "${marker}"
# kind, name and value, separated by tabs; the values are read as they are
while IFS=$'\t' read -r kind name value; do
	test_value "${kind}" "${name}" "${value}"
done <<'EOF'
check	plain word	alice-pw
check	double quote and backslash (the sample of the lint test)	p"w\1
check	single quote	a'b
check	shell syntax is not run	x$(touch /tmp/envfile-pwned)`id` ;&|<>*?!
check	spaces inside	with space  inside
check	hash and a comment-like end	abc # def #
check	UTF-8 characters	ünï©ode€ ß
check	starts with a double quote	"startquote
check	starts with a single quote	'startquote
check	no expansion of variables and specifiers	$HOME ${HOME} %h %u %% $$
check	ends with a backslash	trail\
check	equals signs	a=b=c
check	all ASCII punctuation	!"#$%&'()*+,-./:;<=>?@[\]^_`{|}~
escaped	leading spaces	  lead
raw	quotes and a backslash without escaping	p"w\1
raw	a quoted part without escaping	a "b c" d
EOF
# A line of data cannot end in spaces without tripping whitespace linters
test_value escaped "trailing spaces" "trail  "
if [ -e "${marker}" ]; then
	echo "##### envfile: check: no command of a value ran: FAILED"
	failed=$((failed + 1))
else
	echo "##### envfile: check: no command of a value ran: ok"
fi

echo "##### envfile: ${failed} checks failed"
[ "${failed}" -eq 0 ]
