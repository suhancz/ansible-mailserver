#!/usr/bin/env bash
# Render templates/nftables/ftp_passive.nft.j2 with the defaults of the role
# and check it with nft -c. The cgroup match needs a cgroup that exists, so
# the container shares the cgroup namespace of the runner and gets one of its
# own. Run it in a privileged container from the root of the repository.
set -euo pipefail

dnf -y install nftables python3.12 python3.12-pip >/dev/null
python3.12 -m pip install --quiet jinja2 pyyaml

cgroup=ftp-passive-check
mkdir -p "/sys/fs/cgroup/${cgroup}"

python3.12 - "${cgroup}" >/tmp/ftp_passive.nft <<'PY'
import sys

import jinja2
import yaml

with open("defaults/main.yml", encoding="utf-8") as handle:
    defaults = yaml.safe_load(handle)
with open("templates/nftables/ftp_passive.nft.j2", encoding="utf-8") as handle:
    template = handle.read()
print(
    jinja2.Template(template).render(
        ftp_passive_min_port=defaults["ftp_passive_min_port"],
        ftp_passive_max_port=defaults["ftp_passive_max_port"],
        ftp_cgroup_level=1,
        ftp_cgroup_path=sys.argv[1],
    )
)
PY

echo "##### rendered file"
cat /tmp/ftp_passive.nft

nft -c -f /tmp/ftp_passive.nft
echo "ftp_passive.nft: syntax ok"

# The same check as the validate of tasks/ftp.yml: without the cgroup line
sed "/socket cgroupv2/d" /tmp/ftp_passive.nft | nft -c -f -
echo "ftp_passive.nft without the cgroup line: syntax ok"

# Control: a broken copy must fail, or the checks above prove nothing
sed 's/ct state new/ct state nonsense/' /tmp/ftp_passive.nft >/tmp/broken.nft
if nft -c -f /tmp/broken.nft 2>/dev/null; then
  echo "##### FAILED: nft -c accepted a broken file"
  exit 1
fi
echo "control: a broken file is refused"
