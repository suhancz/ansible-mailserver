# Installing the mail server

`install.sh` installs the mail server with the Ansible role on the machine it runs on. It is the same script for a server (bare metal or virtual machine) and for the container, which runs it at its first start (see [Running the mail server in a container](container.md)). The input is the same in both cases.

Status: new. The container path runs in the CI job _Deployment in a container_, which has not passed yet. The server path has no CI test yet.

## What it does

1. Installs the tooling (unless `--skip-tooling`): Python 3.12, git, the latest `ansible-core` and `Unidecode` for it, and the collections of [collections/requirements.yml](../collections/requirements.yml). Nothing is pinned.
2. Finds the role: the checkout that the script is in, or a clone of `--repo` (`--ref` selects a branch or tag).
3. Runs [install/playbook.yml](../install/playbook.yml) against this machine with your input.

Ansible runs its modules with `/usr/bin/python3.12`. The package tasks therefore depend on the `dnf` module of ansible-core 2.21 and later, which uses the system Python for the DNF bindings (check; it is a technology preview).

## Input

The same as for any Ansible run with the role; the variables are described in the [README](../README.md#role-variables).

- Variable files: all `*.yml`, `*.yaml` and `*.json` files in the directory of `--config` (default `/etc/mailserver`; `/config` with `--container`), in alphabetical order, like a directory of `group_vars`. Ansible Vault files work when `vault-password` in that directory holds the password.
- Extra vars with `-e`: a JSON or YAML mapping, or `@file`; they win over the files. `-e` can be repeated. The environment variable `MAILSERVER_EXTRA_VARS` is the same as one `-e`, and it does not show in the process list; prefer it or `@file` for values with passwords. `key=value` is refused, because it would show on a command line.
- `--secrets-file FILE`: a variable file that is loaded before the directory, so your own values win. The container uses it for the passwords that it generates.

## Examples

```bash
# On a server, from a checkout of the role
sudo mkdir -m 0700 /etc/mailserver
sudo cp docker/vars.example.yml /etc/mailserver/vars.yml   # then edit it
sudo ./install.sh

# The same with an extra var and without keeping the files afterwards
MAILSERVER_EXTRA_VARS='{"public_dns": "no"}' sudo -E ./install.sh --remove-config
```

## The input is only for the install

- Extra vars reach Ansible as files in a private directory (`/run`, mode 0700), which is removed when the script ends; they are never on a command line.
- `--remove-config` deletes the variable files of the directory after a successful run. It is a plain delete: it does not make the files unrecoverable, so keep the files on encrypted storage or outside the server.
- The script keeps no copy of the input. The role writes the passwords that the services need into their own configuration files, as before.

## Not the same on a server and in a container

Only what the container runtime does instead: `--container` sets `mailserver_container`, so that the role skips the firewall, the host name, the kernel modules, the IPv6 settings, the reboot and the file integrity check. It is never detected.
