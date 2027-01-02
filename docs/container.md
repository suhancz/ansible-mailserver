# Running the mail server in a container

The whole deployment can run in one container. The [Dockerfile](../Dockerfile) builds an AlmaLinux 8 image with systemd as PID 1, Ansible and this role. When the container starts, a systemd service runs the [install script](install.md) of the role against the container itself, so the container is configured by the same code as a server. The same image is meant for the tests of the role.

Status: this is the first version. The files are written from the role and from the documentation of the container tools, but no full deployment has run in a container yet, so every statement marked "check" is not verified.

## How it works

1. The image holds the tooling, installed by `install.sh --tooling-only`, and the repositories and packages of the role, installed by `install.sh --packages-only`: the package tasks of the role (`tasks/os/packages.yml`) run with the lists of `files/dnf` and `files/python`, so the packages are where a server has them. Nothing is configured or started at build time, and none of your variables are in the image: `config/` is excluded from the build context by `.dockerignore`.
2. At the first start, [mailserver-converge.service](../docker/mailserver-converge.service) runs [mailserver-converge.sh](../docker/mailserver-converge.sh), which runs `install.sh --container` with your input (next point). Installing and configuring the whole suite can take a long time; follow it with the commands below.
3. The input is the same as on a server, see [Installing the mail server](install.md#input): the role variables of the [Readme](../README.md#role-variables), given in two ways that can be mixed.
   - Variable files: all `*.yml`, `*.yaml` and `*.json` files in `/config`, loaded in alphabetical order like a directory of `group_vars`. Files encrypted with Ansible Vault work when `/config/vault-password` holds the vault password. They are loaded as variables, so they have the same precedence as the variables of a playbook or an inventory, and the role can change them (for example `users`) as it does on a server.
   - Extra vars: the environment variable `MAILSERVER_EXTRA_VARS` holds the value of one `-e` of `ansible-playbook`: a JSON or YAML mapping, or `@file` with a path in the container. (`key=value` pairs are not supported, because they would end up on a command line that other users can read.) They win over the files, as `-e` does. Ansible has no environment variable of its own for extra vars, so this one belongs to the install script.
   - Only `mailserver_container` and the Python interpreter are set by the script, after your input.
4. The service script creates the generated passwords of the role (MariaDB root, backup user, PowerDNS) once and keeps them in the persistent directory `/var/lib/mailserver-state`. Without that, a new container would generate different passwords than the ones in the persistent databases. `install.sh` loads them before your files, so a password that you set yourself wins.
5. At every later start the service script only runs the install again when a file in `/config` or `MAILSERVER_EXTRA_VARS` changed, or the container is new.
6. `--container` sets the variable `mailserver_container` to true. It is false by default and is not detected, so a server is never mistaken for a container. In a container firewalld runs like on a server (the container needs the capability NET_ADMIN): the ports are opened in its zone file, and the runtime publishes them in addition. The nftables rules of the FTP passive ports need the depth of vsftpd.service in the cgroup tree, which a container sees only when it shares the cgroup namespace of its host (`--cgroupns=host`); with a cgroup namespace of its own the role leaves them out and says so. The role skips what the container runtime does instead: the hostname (start the container with the full hostname), the kernel modules, IPv6 settings, the reboot and the file integrity check (AIDE). If you run the role in a container without the script, set `mailserver_container: true` yourself.

## The input is only for the setup

Your variables contain passwords, so they are used only while the role runs.

- Not in the image: `.dockerignore` keeps `config/` out of the build context.
- Not on a command line: the extra vars go to Ansible through a file in a private directory in `/run`, which `install.sh` removes when it ends.
- Not in the running container: when the run has succeeded, or the container is already configured, the service script unmounts `/config` and removes `MAILSERVER_EXTRA_VARS` from the environment that systemd gives to services. After that, `/config` is empty for every process in the container. To change the input, change the files or the variable and recreate the container (`docker compose up -d`); `systemctl restart mailserver-converge` then says that the input is hidden. After a failed run the input stays mounted, so that you can fix it and restart the service.
- What remains: the host sees the environment of the container (`docker inspect`) and the mounted files, so keep secrets in files with restricted access on the host, not in the environment. The root user in the container can read the original environment of PID 1 (`/proc/1/environ`). The generated passwords stay in `/var/lib/mailserver-state` (mode 0700), and the services have their own passwords in their configuration files, as on a server.
- If `/config` is not a mount (the files were copied into the container), the script cannot hide them and prints a warning.

## What the host needs

- Docker with Compose, or Podman. Podman starts a systemd container without extra options; Docker needs the options of the [compose example](../docker-compose.yml): writable cgroup tree, `cgroup: host`, tmpfs for `/run`, `/run/lock` and `/tmp`, and the stop signal `SIGRTMIN+3`.
- A privileged container. The CI jobs of the role run systemd containers this way. Unmounting `/config` needs it too. A smaller set of capabilities (for example `SYS_ADMIN`, `NET_ADMIN` and `/dev/fuse` for the WireGuard and BindFS parts) is not tested yet (check).
- The kernel modules `wireguard`, `iptable_nat` and `ip6table_nat` loaded on the host, because a container cannot load them (check).
- A network with IPv6, because the role writes the IPv6 address of the server into DNS records (check).
- The DNS records, including the reverse record, for the hostname of the container. They are the same as for a server.

## Deploy

1. Put your variables in `config/`, for example by copying [vars.example.yml](../docker/vars.example.yml) to `config/vars.yml` and replacing every value. The same variables that you give to the role on a server work here. The files contain passwords: keep them out of the repository and readable by you only. Extra vars can go in `environment: MAILSERVER_EXTRA_VARS` of the compose file or in `docker run -e`.
2. Set the full hostname in `docker-compose.yml` (`hostname: kolab1.example.org`). It has to be `mailserver_hostname` plus `mailserver_domain`, otherwise the run stops with a message.
3. Build and start: `docker compose up -d --build`.
4. Follow the first configuration: `docker compose exec mailserver journalctl -u mailserver-converge -f`.
5. When the service has finished, the container is healthy (`docker compose ps`). Log in as described in [Logging in to the server](logging-in.md).

An error stops the service with the failed task in the journal. Fix the files in `config/` and run `docker compose exec mailserver systemctl restart mailserver-converge`.

## Persistent storage

The container itself is disposable: the installed packages and everything outside the mounted directories are lost when the container is removed. The directories below have to be on persistent storage (the named volumes of the compose example, or bind mounts). The backup lists of the role ([backup_services.yml](../vars/backup_services.yml)) are the source of the paths.

### Data that must survive

| Directory                             | Content                                                                                             |
| ------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `/var/lib/mysql`                      | MariaDB: Kolab, Roundcube and PowerDNS databases                                                    |
| `/var/lib/dirsrv` and `/etc/dirsrv`   | The LDAP directory (users, aliases, groups)                                                         |
| `/var/lib/imap` and `/var/spool/imap` | Cyrus IMAP: the mailboxes and the mailbox list                                                      |
| `/var/spool/postfix` and `/var/vmail` | The mail queue and the mail directories of Postfix                                                  |
| `/etc/letsencrypt`                    | Certificates and the ACME account                                                                   |
| `/etc/opendkim`                       | DKIM keys (they have to match the DNS records)                                                      |
| `/etc/wireguard`                      | The VPN keys and the client configurations                                                          |
| `/home`                               | The home directories: FTP files, WebDAV data and VPN downloads of the users (check the WebDAV root) |
| `/var/lib/mailserver-state`           | The generated passwords of the role                                                                 |
| `/backup`                             | The backups of the role; use storage that is separate from the rest                                 |

### Configuration with generated secrets

The role writes these files again at every run, but they also contain secrets that were generated at the first setup and are stored in the LDAP directory too. If the directory survives and these files do not, the services cannot log in to each other.

| Directory                                                               | Content                               |
| ----------------------------------------------------------------------- | ------------------------------------- |
| `/etc/kolab`, `/etc/roundcubemail`, `/etc/iRony`, `/etc/kolab-freebusy` | Kolab, Roundcube and the DAV services |
| `/etc/postfix`                                                          | Postfix                               |
| `/etc/opendmarc`                                                        | OpenDMARC                             |

### Optional

`/etc/pdns`, `/etc/pdns-recursor` and `/etc/dnsdist` (DNS, with `public_dns: "yes"`), `/etc/imap` and `/etc/cyrus-imap` (Cyrus configuration), and the data of Redis, Elasticsearch, MongoDB and ClamAV (check the paths of the packages) can be rebuilt by the role. Mount them to avoid downloading and indexing again.

## Operations

- Logs of the setup: `docker compose exec mailserver journalctl -u mailserver-converge`.
- Change the configuration: edit the files in `config/` or the environment variable and recreate the container: `docker compose up -d`. The service script runs the install again when the input changed.
- Update the role: `docker compose up -d --build`. The new container finds the mounted data, the role backs the existing services up before it changes anything and restores them afterwards, as it does on a server. Test this on a copy of the volumes first (check).
- The backup services of the role write to `/backup`; copy that volume off the host.

## Tests

The systemd tests of the role run in containers of the same kind. The CI job _Deployment in a container_ builds this image, deploys the test variables ([extra_vars.yml](../tests/extra_vars.yml) as a file, plus `MAILSERVER_EXTRA_VARS` in the environment), so it also runs `install.sh`, checks that the input is not reachable after the setup, recreates the container on the same volumes and checks the services and the data. It is not blocking yet and has not passed yet.

## Not yet adapted

The role was written for servers. The tasks for fail2ban, the WireGuard kernel module and sysctl tasks and the BindFS mounts were not changed for containers and may need the host settings above or further guards (check).
