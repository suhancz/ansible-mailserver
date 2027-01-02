# Image of the whole mail server deployment. The image holds the tooling
# (systemd as PID 1, Ansible and this role) and the repositories and packages
# of the role, installed at the build by the package tasks of the role from
# the lists of files/dnf and files/python, where a server has them. The
# services are configured and started by the role when the container starts
# (docker/mailserver-converge.sh), the same run as on a server; its package
# tasks find everything in place. See docs/container.md.
# checkov:skip=CKV_DOCKER_7: the role targets the current AlmaLinux 8; the tooling it installs is not pinned either, and CI rebuilds the image on every run
# checkov:skip=CKV_DOCKER_3: systemd runs as PID 1 and needs root; the services of the role drop their privileges themselves
# The base image is the current AlmaLinux 8 init image on purpose (see the Checkov skips above)
# ALMALINUX_VERSION is 8 unless the build says otherwise: the test full-build-el9.yml
# builds the same role on AlmaLinux 9 (--build-arg ALMALINUX_VERSION=9)
ARG ALMALINUX_VERSION=8
# hadolint ignore=DL3007
FROM ghcr.io/almalinux/${ALMALINUX_VERSION}-init:latest

ENV container=docker
# The folder of the collections of the role: the image build installs them here,
# and the scripts of docker/ set the same folder for the playbooks they run
ENV ANSIBLE_COLLECTIONS_PATH=/usr/share/ansible/collections
ENV GOPATH=/root/go
ENV GOMODCACHE=/root/go/pkg/mod
ENV GOCACHE=/root/.cache/go-build
ENV GOBIN=/root/go/bin

# The tooling comes from the install script of the role, the same as on a
# server: the packages of the lists files/dnf/controller.txt and
# files/python/requirements-controller.txt (Python 3.12, the build tools, the
# latest ansible-core, Unidecode for the helper scripts of the role, and
# python-ldap for the LDAP modules) and the collections. Only the script, the
# two lists and the collection list are copied first, so the layer stays
# cached when other files change. The role installs the same lists on the
# target again (tasks/os), which changes nothing in the image.
COPY install.sh /tmp/install/install.sh
COPY files/dnf/controller.txt /tmp/install/files/dnf/controller.txt
COPY files/python/requirements-controller.txt /tmp/install/files/python/requirements-controller.txt
COPY files/python/requirements-common.txt /tmp/install/files/python/requirements-common.txt
COPY files/go/requirements.txt /tmp/install/files/go/requirements.txt
COPY files/go/install.sh /tmp/install/files/go/install.sh
COPY collections/requirements.yml /tmp/install/collections/requirements.yml
COPY collections/requirements-git.yml /tmp/install/collections/requirements-git.yml
COPY collections/install.sh /tmp/install/collections/install.sh
RUN bash /tmp/install/install.sh --tooling-only \
    && rm -rf /tmp/install

# A server has the ip command; Ansible needs it to find the default route
# (ansible_facts.default_ipv4), and the role uses it for the network setup.
# The package is not pinned on purpose, like the rest of the tooling.
# hadolint ignore=DL3041
RUN dnf -y install iproute \
    && dnf clean all

# The repositories and the packages of the role: install.sh runs the package
# tasks of the role (tasks/os/packages.yml) with the lists of files/dnf and
# files/python. Only the files that these tasks need are copied, so the layer
# stays cached (the buildx cache of the CI jobs) when the rest of the role
# changes. tasks/main.yml is there for install.sh, which takes this directory
# for the role when it has that file.
COPY install.sh /tmp/role/install.sh
COPY install/packages.yml /tmp/role/install/packages.yml
COPY meta/main.yml /tmp/role/meta/main.yml
COPY tasks/main.yml /tmp/role/tasks/main.yml
COPY tasks/os /tmp/role/tasks/os
COPY handlers/main.yml /tmp/role/handlers/main.yml
COPY filter_plugins /tmp/role/filter_plugins
COPY files/dnf /tmp/role/files/dnf
COPY files/python /tmp/role/files/python
COPY files/go /tmp/role/files/go
COPY files/ldap /tmp/role/files/ldap
RUN bash /tmp/role/install.sh --container --skip-tooling --packages-only \
    && rm -rf /tmp/role

COPY . /opt/ansible/roles/ansible_mailserver
COPY docker/mailserver-converge.sh /usr/local/sbin/mailserver-converge
COPY docker/mailserver-converge.service /etc/systemd/system/mailserver-converge.service

RUN chmod 0755 /usr/local/sbin/mailserver-converge \
    && systemctl enable mailserver-converge.service

# Mail (SMTP, submission, SMTPS, IMAP, IMAPS, POP3, POP3S, ManageSieve), web, FTP,
# DNS and WireGuard; publish only what you use
EXPOSE 25 465 587 143 993 110 995 4190 80 443 21 53/tcp 53/udp 25472/udp

# Healthy when the first-start configuration is done and the main services run
HEALTHCHECK --start-period=90m --interval=60s --timeout=20s \
  CMD ["systemctl", "is-active", "--quiet", "mailserver-converge.service", "postfix", "cyrus-imapd", "httpd", "mariadb"]

# systemd shuts down on SIGRTMIN+3, not on SIGTERM
STOPSIGNAL SIGRTMIN+3
CMD ["/usr/sbin/init"]
