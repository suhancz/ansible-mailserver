# Container

The `Dockerfile` builds an AlmaLinux 8 image with systemd as PID 1, Ansible and
this role. The image holds the tooling and the repositories and packages of the
role, which the package tasks of the role install at the build
(`docker/mailserver-packages.sh`, with the lists of `files/dnf` and
`files/python`). The services are configured and started by the role when the
container starts, the same way as on a server; its package tasks find
everything in place and change nothing, except that a package is upgraded when
the repository has a newer one by then.

## Run it

The container needs systemd, so it runs privileged with the cgroup tree:

    docker run -d --name mailserver --hostname mail.example.com \
      --privileged --cgroupns=host --stop-signal=SIGRTMIN+3 \
      --tmpfs /run --tmpfs /run/lock --tmpfs /tmp --shm-size=2g \
      -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
      -v "$PWD/config:/config:ro" \
      -v mailserver-state:/var/lib/mailserver-state \
      ansible-mailserver:latest

The first start takes a long time: `mailserver-converge.service` runs the whole
role. The healthcheck waits up to 90 minutes before it counts failures.

## Input

- `/config`: files `*.yml`, `*.yaml` and `*.json`, read as variables of the
  role (see the README).
- `MAILSERVER_EXTRA_VARS`: one JSON or YAML mapping, read after the files, so it
  wins.
- `MAILSERVER_TAGS`: comma-separated tags of the role; only for tests, a real
  server needs the whole role.

The passwords that the administrator does not set are generated once and kept in
`/var/lib/mailserver-state/secrets.yml`; keep that directory on a volume.

## After the first run

When the run has succeeded, `/config` is unmounted and `MAILSERVER_EXTRA_VARS`
is removed from the environment of the services, so the input is not reachable
in the running container. A restart does nothing while the input is the same
(`/etc/mailserver-converged.sha256`). To apply a change, recreate the container
with the new input on the same volumes.

## Ports

25, 465, 587 (mail submission), 143, 993 (IMAP), 110, 995 (POP3), 80, 443, 21 (FTP), 53 (DNS, TCP and UDP) and 51820/udp
(WireGuard). The role does not enable ManageSieve (port 4190). Publish only what you use.

## Tests

`.github/workflows/full-build.yml` builds the image and deploys the role with
Pebble as the ACME server (`tests/container_deploy.sh`, variables in
`tests/extra_vars.yml`). Its result is published on the branch `ci-results`.
