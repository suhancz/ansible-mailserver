# Upgrade test: fresh install and 2.x to 3.x in CI

[Index](../TODO.md)

Owner request (2026-12-18): test both a fresh Kolab install and an upgrade in CI. The upgrade test builds a machine with the role of `main` (2.7.2: Horde, Dovecot, PostfixAdmin), then applies the role of `feature/kolab` to it. The test, its tools and its configs are temporary: they are deleted in the last commit before the merge of PR #65, together with `TODO.md` and `todo/`.

Nothing below was run. Every statement about 2.x is read from the files of `origin/main` on 2026-12-18.

## What was read about 2.x

- `main` is 2.7.2 (`VERSION`). It has no `Dockerfile`, no `install.sh`, no `docker/mailserver-converge.sh`, no `tests/container_deploy.sh` and no `tests/extra_vars.yml`; its tasks are flat files (`tasks/horde.yml`, `tasks/httpd.yml`, `tasks/packages.yml`, ...).
- `.github/workflows/tests.yml` of `main` never deploys the whole role: it renders the backup templates and runs the backup and restore playbooks against a few installed services (MariaDB, 389-ds, vsftpd). So a full 2.x deployment in a container has never run in CI, and it is not known to work.
- Where the 2.x Horde was reachable (from the files, not from a running server):
  - on every vhost, `files/httpd/php-horde-horde.conf` (deployed to `/etc/httpd/conf.d/php-horde-horde.conf` by `tasks/horde.yml`) aliases `/horde` to `/usr/share/horde`, with a rewrite to `rampage.php` for missing files and a rewrite of `/horde/rpc/...` to `index.php`;
  - on its own vhost `horde.<domain>` (`templates/httpd/horde-le-ssl.conf.j2`, deployed as `/etc/httpd/conf.d/993-horde.<domain>-le-ssl.conf`, with the aliases `horde.<custom domain>` and `autodiscover.<domain>`), Horde is at the root: `DocumentRoot /usr/share/horde`, `/rpc` rewritten to `index.php`, and `Alias /Microsoft-Server-ActiveSync`, `/autodiscover/autodiscover.xml` (three spellings) to `/usr/share/horde/rpc.php`;
  - the applications are `imp`, `ingo`, `kronolith`, `mnemo`, `nag`, `passwd`, `turba` and `wicked` (`tasks/horde.yml`, `files/horde/`); the config is in `/etc/horde/`, the database is `horde` with the user `hordeuser`.
- The feature role (`bfa4f5d20`) redirects both forms on a server with `horde_legacy` (`tasks/kolab/detect_legacy_horde.yml`: `/var/www/horde`, or a file with `horde` in its name in `/etc/httpd/conf.d`). It does not delete `php-horde-horde.conf` or `993-horde.<domain>*.conf`. Whether the install directory the detection looks for is the real one (2.x installs Horde from packages into `/usr/share/horde`, not `/var/www/horde`) is not shown; the config files of 2.x make the second test true, so the detection is probably right on a real 2.x machine, and the upgrade test must prove it.
- `horde.suhan.cz` could not be fetched from the assistant's tools (2026-12-18), so no real 2.x URL has been seen.

## Plan

Both tests are in one workflow, `.github/workflows/upgrade-test.yml`, with the helper files in `tests/upgrade/`. They run on pushes to `feature/kolab` and by hand, are not blocking, and publish masked JSON logs on `ci-results` like the other jobs.

- [ ] Fresh install test: call `tests-container.yml` (the container of the feature branch with Pebble) and add the checks of the legacy rules: `horde_legacy` and `postfixadmin_legacy` are false, `/horde/` answers 404 and the redirects of the old addresses do not exist (owner rule of 2026-11-30).
- [ ] 2.x baseline job: a privileged systemd container (`quay.io/almalinuxorg/8-init`, as in `probe-php-matrix.yml`) with the role of `main` checked out as `old/`, with Pebble as the ACME server, and the whole 2.x role deployed with the variables that 2.x needs. This job only deploys 2.x and publishes the result; the upgrade step is added when it passes.
- [ ] Dockerizing `main` (only if the baseline job needs it): changes to `main` are released as a 2.x patch release (a new `VERSION` such as 2.7.3, published by `release.yml`), never left on a side branch. Rules for these changes: the packages come from the requirements files (`files/dnf/*.txt`, `files/python/requirements-*.txt`, `collections/requirements.yml`) that both the Ansible tasks and the Dockerfile read, so a package is listed in one place; no change that alters a real 2.x server. A `2.x` maintenance branch is an open decision in the index.
- [ ] Recorder step, run before and after the upgrade and published in the log: `ls -l /etc/httpd/conf.d`, `grep -rn Alias /etc/httpd/conf.d`, `httpd -S`, and the HTTP status of the candidate Horde URLs (`/horde/`, `/horde/rpc.php/principals/`, `/horde/kronolith/`, `horde.<domain>/`, `horde.<domain>/rpc.php`, `/Microsoft-Server-ActiveSync`, `/autodiscover/autodiscover.xml`, `/.well-known/caldav`). This is the investigation of where the 2.x URIs are; its result goes into this file and sets the redirects.
- [ ] Seed data on 2.x before the upgrade: a PostfixAdmin mailbox and alias, a message in the Dovecot Maildir, a Horde calendar event, a task, a contact and a note, so that the checks after the upgrade can find them (see the data migration items in [migration](migration.md)).
- [ ] Upgrade step: put the role of `feature/kolab` in the same running container (`new/`), run `install.sh` with the same variables and the same Pebble, with the tooling of the new role installed. Check the services, the `kolab-web` status codes, the redirects of the old Horde and PostfixAdmin addresses, and that the seeded data is found. A failed 2.x deployment, a failed upgrade and a failed check are three different results in the log.
- [ ] Compare the recorder logs of 2.x and 3.x, and fix the vhost (rewrites, redirects, the leftover `php-horde-horde.conf` and `993-horde.*` files) from what the 2.x container really serves.
- [ ] Test that the detection facts are false on the fresh container and true on the 2.x container (owner rule of 2026-11-30: a test on a clean host and on an old host).
- [ ] Removal: before the merge of PR #65, delete `.github/workflows/upgrade-test.yml`, `tests/upgrade/`, any 2.x-only helper in `tests/`, and this file together with the rest of `todo/`; the fresh install test stays as the call of `tests-container.yml`.
