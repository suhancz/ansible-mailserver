#!/bin/bash
# Installs the repositories and the packages of the role into the image at
# the build (see the Dockerfile): it runs the package tasks of the role
# (tasks/packages.yml) with the lists of files/dnf and files/python, so that
# everything is where a server has it, and the first start of the container
# finds it in place. Nothing is configured or started. The same tasks run at
# the first start again (docker/mailserver-converge.sh); they change nothing,
# only upgrade a package when the repository has a newer one by then.
#
# The argument is the directory that holds the role (default
# /opt/ansible/roles).
set -euo pipefail

roles_path="${1:-/opt/ansible/roles}"

# The playbook is written here and not kept as a file of the repository, as in
# mailserver-converge.sh
playbook=/run/mailserver-packages.yml
cat >"${playbook}" <<'EOF'
---
- name: Install the repositories and the packages of the role
  hosts: all
  gather_facts: true
  vars:
    mailserver_container: true
    mailserver_image_build: true
  tasks:
    - name: Run the package tasks of the role
      ansible.builtin.include_role:
        name: ansible_mailserver
        tasks_from: packages.yml
EOF
export ANSIBLE_ROLES_PATH="${roles_path}"
export ANSIBLE_FORCE_COLOR=0
ansible-playbook -i localhost, -c local \
	-e ansible_python_interpreter=/usr/bin/python3.12 \
	"${playbook}"
rm -f "${playbook}"
dnf clean all

# The packages have created the data directories of the services (/etc/pdns,
# /etc/wireguard, /var/lib/mysql ...), which the backup before the deploy takes
# for services that exist and tries to back up and stop. The first start of a
# container has nothing to back up, so mailserver-converge.sh skips that step
# while this file exists and removes it after the first successful run.
touch /etc/mailserver-image-unconfigured
