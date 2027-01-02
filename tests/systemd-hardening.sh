#!/bin/bash
# Runs inside an AlmaLinux 8 container with systemd (see
# .github/workflows/systemd-hardening.yml). The repository is mounted on /repo.
# The drop-ins of the role (files/systemd/hardening-*.conf) are installed the
# way tasks/systemd/hardening.yml does it, on the real httpd and vsftpd and on
# a fake instance of the template dirsrv@ (the directory server needs a set-up
# that this test does not do). A fake unit without drop-in is the control: it
# shows that the checks can tell a sandboxed process from a plain one.
set -u

fail() {
	echo "FAIL: $*"
	journalctl -u httpd -u vsftpd -u 'dirsrv@fake' --no-pager -n 40
	exit 1
}

dnf -y -q install httpd vsftpd curl >/dev/null ||
	fail "the packages did not install"

units=(httpd vsftpd dirsrv@)
for unit in "${units[@]}"; do
	install -d "/etc/systemd/system/${unit}.service.d"
	cp /repo/files/systemd/hardening-kernel.conf \
		"/etc/systemd/system/${unit}.service.d/"
done
for unit in vsftpd dirsrv@; do
	cp /repo/files/systemd/hardening-privileges.conf \
		"/etc/systemd/system/${unit}.service.d/"
done

cat >/etc/systemd/system/dirsrv@.service <<'EOF'
[Unit]
Description=Fake directory server %i

[Service]
ExecStart=/bin/sleep infinity
EOF
cat >/etc/systemd/system/plain.service <<'EOF'
[Unit]
Description=Fake service without drop-in

[Service]
ExecStart=/bin/sleep infinity
EOF

# vsftpd of EL8 listens on IPv6 only by default; a container may have none
sed -i -e 's/^listen=.*/listen=YES/' -e 's/^listen_ipv6=.*/listen_ipv6=NO/' \
	/etc/vsftpd/vsftpd.conf

systemctl daemon-reload
systemctl start plain httpd vsftpd dirsrv@fake ||
	fail "a service did not start with its drop-ins"
sleep 2

# The mode of /proc/sys: its own mount when there is one (the sandbox makes it
# read-only), else the mode of /proc, which a plain process sees as it is
proc_sys_mode() {
	awk '$5 == "/proc/sys" { split($6, o, ","); sys = o[1] }
		$5 == "/proc" { split($6, o, ","); proc = o[1] }
		END { print (sys != "" ? sys : proc) }' "/proc/$1/mountinfo"
}

# check UNIT EXPECTED_NO_NEW_PRIVS EXPECTED_PROC_SYS_MODE
check() {
	local unit="$1" pid nnp mode
	pid="$(systemctl show -p MainPID --value "${unit}")"
	[ "${pid:-0}" -gt 0 ] || fail "${unit} has no main process"
	nnp="$(awk '/^NoNewPrivs:/ { print $2 }' "/proc/${pid}/status")"
	mode="$(proc_sys_mode "${pid}")"
	echo "${unit}: NoNewPrivs=${nnp}, /proc/sys ${mode}"
	[ "${nnp}" = "$2" ] || fail "${unit}: NoNewPrivs is ${nnp}, not $2"
	[ "${mode}" = "$3" ] || fail "${unit}: /proc/sys is ${mode}, not $3"
}

property() {
	local value
	value="$(systemctl show -p "$2" --value "$1")"
	echo "${1}: ${2}=${value}"
	[ "${value}" = "$3" ] || fail "${1}: ${2} is ${value}, not $3"
}

check plain 0 rw
check httpd 0 ro
check vsftpd 1 ro
check dirsrv@fake 1 ro

for unit in httpd vsftpd dirsrv@fake; do
	property "${unit}" ProtectKernelTunables yes
	property "${unit}" ProtectKernelModules yes
	property "${unit}" ProtectControlGroups yes
done
property vsftpd NoNewPrivileges yes
property dirsrv@fake NoNewPrivileges yes
property httpd NoNewPrivileges no

# The real daemons still do their work behind the sandbox
code="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1/)"
echo "httpd answers with HTTP ${code}"
[[ "${code}" =~ ^[2-4][0-9][0-9]$ ]] || fail "httpd does not answer"
banner="$(timeout 10 bash -c \
	'exec 3<>/dev/tcp/127.0.0.1/21; head -n 1 <&3' || true)"
echo "vsftpd banner: ${banner}"
[[ "${banner}" == 220* ]] || fail "vsftpd does not answer"

systemctl restart httpd vsftpd dirsrv@fake ||
	fail "a service did not restart"
systemctl is-active httpd vsftpd dirsrv@fake >/dev/null ||
	fail "a service is not active after the restart"

echo "The sandboxing drop-ins work"
