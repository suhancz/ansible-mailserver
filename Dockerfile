# Image of the 2.x mail server deployment. The image holds the tooling
# (systemd as PID 1, Ansible and this role) and the repositories and packages
# of the role, installed at the build by the package tasks of the role from
# the lists of files/dnf and files/python, where a server has them. The
# services are configured and started by the role when the container starts
# (docker/mailserver-converge.sh), the same run as on a server; its package
# tasks find everything in place. See docs/container.md.
# checkov:skip=CKV_DOCKER_7: the role targets the current AlmaLinux 8; the tooling it installs is not pinned either, and CI rebuilds the image on every run
# checkov:skip=CKV_DOCKER_3: systemd runs as PID 1 and needs root; the services of the role drop their privileges themselves
# The base image is the current AlmaLinux 8 init image on purpose (see the Checkov skips above)
# hadolint ignore=DL3007
FROM ghcr.io/almalinux/8-init:latest

ENV container=docker
# The folder of the collections of the role: the image build installs them here,
# and the scripts of docker/ set the same folder for the playbooks they run
ENV ANSIBLE_COLLECTIONS_PATH=/usr/share/ansible/collections

# The tooling comes from the requirements files of the role, the same files that
# a server and the CI jobs read: the DNF packages of files/dnf/controller.txt
# (Python 3.12, the build tools, git), the Python packages of
# files/python/requirements-controller.txt (the latest ansible-core and the
# modules it needs) and the collections of collections/requirements.yml. Only
# these three files are copied first, so the layer stays cached when other
# files change.
COPY files/dnf/controller.txt /tmp/install/files/dnf/controller.txt
COPY files/python/requirements-controller.txt /tmp/install/files/python/requirements-controller.txt
COPY collections/requirements.yml /tmp/install/collections/requirements.yml
COPY collections/requirements-git.yml /tmp/install/collections/requirements-git.yml
COPY collections/install.sh /tmp/install/collections/install.sh
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# hadolint ignore=DL3041,DL3013
RUN grep -v -e '^#' -e '^$' /tmp/install/files/dnf/controller.txt \
      | xargs dnf -y install iproute \
    && dnf clean all \
    && python3.12 -m pip install --no-cache-dir --upgrade pip \
    && python3.12 -m pip install --no-cache-dir \
      -r /tmp/install/files/python/requirements-controller.txt \
    && bash /tmp/install/collections/install.sh \
      /tmp/install/collections/requirements.yml \
      "${ANSIBLE_COLLECTIONS_PATH}" \
    && rm -rf /tmp/install

# The repositories and the packages of the role: the package tasks of the role
# (tasks/packages.yml) run with the lists of files/dnf and files/python. Only
# the files that these tasks need are copied, so the layer stays cached (the
# buildx cache of the CI jobs) when the rest of the role changes.
COPY meta/main.yml /tmp/roles/ansible_mailserver/meta/main.yml
COPY tasks/packages.yml /tmp/roles/ansible_mailserver/tasks/packages.yml
COPY tasks/manage_packages.yml /tmp/roles/ansible_mailserver/tasks/manage_packages.yml
COPY handlers/main.yml /tmp/roles/ansible_mailserver/handlers/main.yml
COPY files/dnf /tmp/roles/ansible_mailserver/files/dnf
COPY files/python /tmp/roles/ansible_mailserver/files/python
COPY docker/mailserver-packages.sh /tmp/mailserver-packages.sh
RUN bash /tmp/mailserver-packages.sh /tmp/roles \
    && rm -rf /tmp/roles /tmp/mailserver-packages.sh

COPY . /opt/ansible/roles/ansible_mailserver
COPY docker/mailserver-converge.sh /usr/local/sbin/mailserver-converge
COPY docker/mailserver-converge.service /etc/systemd/system/mailserver-converge.service

RUN chmod 0755 /usr/local/sbin/mailserver-converge \
    && systemctl enable mailserver-converge.service

# Mail (SMTP, submission, SMTPS, IMAP, IMAPS, POP3, POP3S, ManageSieve), web, FTP,
# DNS and WireGuard; publish only what you use
EXPOSE 25 465 587 143 993 110 995 80 443 21 53/tcp 53/udp 25472/udp

# Healthy when the first-start configuration is done and the main services run
HEALTHCHECK --start-period=90m --interval=60s --timeout=20s \
  CMD ["systemctl", "is-active", "--quiet", "mailserver-converge.service", "postfix", "dovecot", "httpd", "mariadb"]

# systemd shuts down on SIGRTMIN+3, not on SIGTERM
STOPSIGNAL SIGRTMIN+3
CMD ["/usr/sbin/init"]
