# Installing the mail server

`install.sh` installs the mail server with the Ansible role. It is the same script for a server (bare metal or virtual machine), for the container, which runs it at its first start (see [Running the mail server in a container](container.md)), and for a server that you reach over SSH from your own machine (Linux or macOS). The input is the same in every case.

Status: new. The container path runs in the CI job _Deployment in a container_, which has not passed yet. The two server paths have no CI test yet.

## Two ways to run it

|                                             | On the server                                               | From your machine (`--host`)                                                                              |
| ------------------------------------------- | ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Where Ansible runs                          | on the server                                               | on your machine                                                                                           |
| Where the variable files and extra vars are | on the server                                               | on your machine only                                                                                      |
| Where the role and its templates are read   | on the server                                               | on your machine                                                                                           |
| What is installed on the server             | Python, Ansible, the collections, the role and the services | Python 3.12, its `Unidecode` package and the services                                                     |
| What is installed on your machine           | -                                                           | nothing by the script; it needs `ansible-core`, `ssh` and Bash 3.2 or newer (and `git` to clone the role) |
| Needs                                       | root, AlmaLinux 8                                           | SSH access to the server                                                                                  |

The second way keeps your passwords off the server: the variable files are read on your machine, and the server only gets what the role writes into the configuration of its services.

## What it does

On the server:

1. Installs the tooling (unless `--skip-tooling`): Python 3.12, Git, the latest `ansible-core` and `Unidecode` for it, and the collections of [collections/requirements.yml](../collections/requirements.yml). Nothing is pinned.
2. Finds the role: the checkout that the script is in, or a clone of `--repo` (`--ref` selects a branch or tag).
3. Runs [install/playbook.yml](../install/playbook.yml) against this machine with your input.

With `--host`:

1. Installs Python 3.12, `Unidecode`, `tar`, `bzip2` and `findutils` on the server over SSH with `dnf` (unless `--skip-tooling`). This part is for AlmaLinux 8; the script does not check the system of the server.
2. Finds the role as above and installs the collections into a private temporary directory on your machine (unless `--skip-tooling`, then yours are used).
3. Writes a temporary inventory with the server and runs the same playbook over SSH.

Ansible runs its modules with the interpreter of `--python` (default `/usr/bin/python3.12`). The package tasks therefore depend on the `dnf` module of ansible-core 2.21 and later, which uses the system Python for the DNF bindings (check; it is a technology preview). The playbook gathers the facts, as the playbooks of a server do.

## Input

The same as for any Ansible run with the role; the variables are described in the [Readme](../README.md#role-variables).

- Variable files: all `*.yml`, `*.yaml` and `*.json` files in the directory of `--config` (default `/etc/mailserver`; `/config` with `--container`), in alphabetical order, like a directory of `group_vars`. Ansible Vault files work when `vault-password` in that directory holds the password.
- Extra vars with `-e`: a JSON or YAML mapping, or `@file`; they win over the files. `-e` can be repeated. The environment variable `MAILSERVER_EXTRA_VARS` is the same as one `-e`, and it does not show in the process list; prefer it or `@file` for values with passwords. `key=value` is refused, because it would show on a command line.
- `--secrets-file FILE`: a variable file that is loaded before the directory, so your own values win. The container uses it for the passwords that it generates.

## Options of the remote mode

- `--host HOST`: the server (name or address). This switches the remote mode on.
- `--user USER`: the SSH user, default `root`.
- `--port PORT`: the SSH port, default 22.
- `--key FILE`: the SSH private key, default the SSH agent and the keys of `~/.ssh`.
- `--become`: the user is not root; Ansible and the preparation of the server use `sudo` without a password.

The SSH host key is checked as usual: connect to the server once with `ssh` first, or set `ANSIBLE_HOST_KEY_CHECKING` yourself. The SSH login has to work without a password prompt (`BatchMode`).

## Linux and macOS as the controller

The part of the script that runs on your machine in the remote mode uses only what Linux and macOS both have: Bash 3.2 (the one of macOS; no empty array under `set -u`), plain `readlink` instead of `readlink -f`, a shell loop instead of `find -quit`, and `mktemp -d` with a template. On macOS it sets `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES`, the workaround of the [Ansible FAQ](https://docs.ansible.com/projects/ansible/latest/reference_appendices/faq.html) for the error _A worker was found in a dead state_; reports say it is not always enough on newer macOS versions.

Install `ansible-core` on your machine with your own tool (for example `pipx`, `pip` or Homebrew). The script does not do it, because that depends on the system.

## Examples

```bash
# On a server, from a checkout of the role
sudo mkdir -m 0700 /etc/mailserver
sudo cp docker/vars.example.yml /etc/mailserver/vars.yml   # then edit it
sudo ./install.sh

# The same with an extra var and without keeping the files afterwards
MAILSERVER_EXTRA_VARS='{"public_dns": "no"}' sudo -E ./install.sh --remove-config

# From your own machine, over ssh; the files stay on your machine
./install.sh --host server.example.org --key ~/.ssh/id_ed25519 \
  --config ~/mailserver-config
```

## The input is only for the install

- Extra vars reach Ansible as files in a private directory (`/run`, or the runtime or temporary directory of your user in the remote mode; mode 0700), which is removed when the script ends; they are never on a command line.
- `--remove-config` deletes the variable files of the directory after a successful run. It is a plain delete: it does not make the files unrecoverable, so keep the files on encrypted storage or outside the server.
- The script keeps no copy of the input. The role writes the passwords that the services need into their own configuration files, as before.

## Not the same on a server and in a container

Only what the container runtime does instead: `--container` sets `mailserver_container`, so that the role skips (firewalld runs in the container; the nftables rules of the FTP passive ports need `--cgroupns=host`) the hostname, the kernel modules, the IPv6 settings, the reboot and the file integrity check. It is never detected.

## Not verified

- The remote mode has not run, on Linux or on macOS: the SSH test job runs the backup tests over SSH, not this script. The macOS changes follow reports and documentation; nothing ran on a Mac.
- The tasks of the role that read files, run commands or delegate to the machine that runs Ansible (a `lookup`, `local_action` or `delegate_to: localhost`) have not been checked for the remote mode; they would act on your machine, not on the server.
- Whether the discovery of the Python interpreter could replace `--python` is not known; the SSH test job shows it.
