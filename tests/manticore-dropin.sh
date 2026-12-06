#!/bin/bash
# Runs inside an AlmaLinux 8 container with systemd (see
# .github/workflows/manticore-dropin.yml). The repository is mounted on /repo.
# A fake mongod listens on 127.0.0.1:27017 after a delay and a fake manticore
# unit carries the real drop-in, so the wait loop, the $$ escaping and the
# ordering are tested by systemd itself.
set -u

fail() {
  echo "FAIL: $*"
  journalctl -u manticore -u mongod --no-pager -n 40
  exit 1
}

dnf -y -q install python3 >/dev/null || fail "python3 did not install"

install -d /etc/systemd/system/manticore.service.d
cp /repo/files/systemd/manticore-mongod.conf \
  /etc/systemd/system/manticore.service.d/mongod.conf

cat >/usr/local/bin/fake-mongod.py <<'EOF'
import socket
import time

time.sleep(float(open("/etc/fake-mongod-delay").read()))
server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("127.0.0.1", 27017))
server.listen(5)
while True:
    time.sleep(60)
EOF

cat >/etc/systemd/system/mongod.service <<'EOF'
[Unit]
Description=Fake MongoDB

[Service]
ExecStart=/usr/bin/python3 /usr/local/bin/fake-mongod.py
EOF

cat >/etc/systemd/system/manticore.service <<'EOF'
[Unit]
Description=Fake Manticore

[Service]
ExecStart=/bin/sleep infinity
EOF

systemctl daemon-reload
systemctl cat manticore | grep -q '^ExecStartPre=' ||
  fail "the drop-in is not loaded"

start_manticore() {
  echo "$1" >/etc/fake-mongod-delay
  systemctl stop manticore mongod 2>/dev/null
  local begin end
  begin=$(date +%s)
  systemctl start manticore
  RC=$?
  end=$(date +%s)
  TOOK=$((end - begin))
  echo "MongoDB delay ${1}s: exit ${RC}, took ${TOOK}s"
}

start_manticore 0
[ "$RC" -eq 0 ] || fail "manticore did not start with MongoDB up"
[ "$TOOK" -lt 10 ] || fail "manticore waited although MongoDB was up"

start_manticore 6
[ "$RC" -eq 0 ] || fail "manticore did not wait for a slow MongoDB"
[ "$TOOK" -ge 5 ] || fail "manticore did not wait for MongoDB"
[ "$TOOK" -le 20 ] || fail "manticore waited too long"

start_manticore 999
[ "$RC" -ne 0 ] || fail "manticore started without MongoDB"
[ "$TOOK" -ge 28 ] || fail "the wait loop ended too early"
[ "$TOOK" -le 60 ] || fail "the wait loop took too long"
journalctl -u manticore --no-pager | grep -q 'MongoDB does not listen' ||
  fail "the failure message is not in the journal"

echo "The Manticore drop-in works"
