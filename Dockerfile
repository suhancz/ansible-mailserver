# Image of the whole mail server deployment. The image only holds the tooling:
# systemd as PID 1, Ansible and this role. The services themselves are installed
# and configured by the role when the container starts (docker/mailserver-converge.sh),
# so the container is configured exactly like a server. See docs/container.md.
FROM quay.io/almalinuxorg/8-init:latest

ENV container=docker
# The role runs against the system Python of AlmaLinux 8 (it has the dnf bindings),
# which ansible-core 2.16 still supports as a target
ARG ANSIBLE_CORE_SPEC="ansible-core>=2.16,<2.17"

RUN dnf -y install python3.12 python3.12-pip git tar bzip2 findutils \
    && python3.12 -m pip install --no-cache-dir "${ANSIBLE_CORE_SPEC}" \
    && dnf clean all

COPY collections/requirements.yml /tmp/requirements.yml
RUN ansible-galaxy collection install -r /tmp/requirements.yml \
      -p /usr/share/ansible/collections \
    && rm -f /tmp/requirements.yml

COPY . /opt/ansible/roles/ansible_mailserver
COPY docker/playbook.yml /opt/ansible/playbook.yml
COPY docker/mailserver-converge.sh /usr/local/sbin/mailserver-converge
COPY docker/mailserver-converge.service /etc/systemd/system/mailserver-converge.service

RUN chmod 0755 /usr/local/sbin/mailserver-converge \
    && systemctl enable mailserver-converge.service

# Mail (SMTP, submission, SMTPS, IMAP, IMAPS, POP3, POP3S, ManageSieve), web, FTP,
# DNS and WireGuard; publish only what you use
EXPOSE 25 465 587 143 993 110 995 4190 80 443 21 53/tcp 53/udp 25472/udp

# Healthy when the first-start configuration is done and the main services run
HEALTHCHECK --start-period=90m --interval=60s --timeout=20s \
  CMD systemctl is-active --quiet mailserver-converge.service postfix cyrus-imapd httpd mariadb

# systemd shuts down on SIGRTMIN+3, not on SIGTERM
STOPSIGNAL SIGRTMIN+3
CMD ["/usr/sbin/init"]
