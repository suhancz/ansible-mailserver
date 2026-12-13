#!/bin/bash
# Runs inside an AlmaLinux 8 container with systemd (see
# .github/workflows/envfile-unquoted.yml). Probes whether this systemd supports
# LoadCredential=: a unit passes a file that only root can read to a process
# that runs as an unprivileged user, and the process writes what it reads to a
# file. The probe only reports ("supported" or "not supported") and always
# exits with 0.
set -u

secret_file=/etc/credprobe.secret
out_file=/run/credprobe.out
secret="s3cret with spaces, quotes \" ' and a backslash \\"

echo "systemd: $(systemctl --version | head -n 1), package $(rpm -q systemd)"

printf '%s\n' "${secret}" >"${secret_file}"
chmod 600 "${secret_file}"

cat >/etc/systemd/system/credprobe.service <<'EOF'
[Unit]
Description=Reads a root-only file through LoadCredential

[Service]
Type=oneshot
User=nobody
LoadCredential=pw:/etc/credprobe.secret
ExecStart=/usr/bin/bash -c 'echo "CREDENTIALS_DIRECTORY=$$CREDENTIALS_DIRECTORY"; head -n 1 "$$CREDENTIALS_DIRECTORY/pw" >/run/credprobe.out'
EOF
systemctl daemon-reload

rm -f "${out_file}"
systemctl start credprobe.service </dev/null 2>&1
rc=$?
echo "start of the unit: exit ${rc}"
journalctl -u credprobe.service --no-pager -n 20 -o cat
journalctl -b --no-pager -o cat -g "credprobe|LoadCredential" | tail -n 10

if [ "${rc}" -eq 0 ] && [ -f "${out_file}" ] &&
	[ "$(cat "${out_file}")" = "${secret}" ]; then
	echo "##### loadcredential: supported: the unprivileged user read the root-only file"
else
	echo "##### loadcredential: not supported: the unprivileged user did not get the file"
fi
exit 0
