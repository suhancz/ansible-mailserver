# Image of the whole mail server deployment. The image only holds the tooling:
# systemd as PID 1, Ansible and this role. The services themselves are installed
# and configured by the role when the container starts (docker/mailserver-converge.sh),
# so the container is configured exactly like a server. See docs/container.md.
# checkov:skip=CKV_DOCKER_7: the role targets the current AlmaLinux 8; the tooling it installs is not pinned either, and CI rebuilds the image on every run
# checkov:skip=CKV_DOCKER_3: systemd runs as PID 1 and needs root; the services of the role drop their privileges themselves
# The base image is the current AlmaLinux 8 init image on purpose (see the Checkov skips above)
# hadolint ignore=DL3007
FROM quay.io/almalinuxorg/8-init:latest

ENV container=docker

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
COPY collections/requirements.yml /tmp/install/collections/requirements.yml
RUN bash /tmp/install/install.sh --tooling-only \
    && rm -rf /tmp/install

# A server has the ip command; Ansible needs it to find the default route
# (ansible_default_ipv4), and the role uses it for the network setup.
# The package is not pinned on purpose, like the rest of the tooling.
# hadolint ignore=DL3041
RUN dnf -y install iproute \
    && dnf clean all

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
