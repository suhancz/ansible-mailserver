# CI and tests

[Index](../TODO.md)

Results are read from the branch `ci-results` (masked JSON logs).

- [ ] in progress: urgency high: cache the image layers of the full build
  between runs, so
  the package installs are not repeated on every run. Today `docker build` in
  `full-build.yml` runs on a fresh runner without a layer cache. The package
  steps take about 2.5 of the 6 minutes of role time seen up to the EL7 task
  (`Install packages` about 2 minutes, `Install PHP 7.4 packages` about 30
  seconds). Option: `docker/build-push-action` with `cache-from` and
  `cache-to` of `type=gha`, and a layer that installs the packages from the
  requirements files (`files/dnf/*.txt`). Needs: the repository setup of the
  role (Remi and the `php:remi-7.4` module, PowerDNS key and repositories,
  MongoDB, COPR) must run at image build time, for example the package tasks
  by tag; the layer is rebuilt when a list or `tasks/packages.yml` changes;
  keep one scheduled job without the cache so the fresh-server path stays
  tested. Both parts are written and have run (2026-12-20, read in the files, not in
  a build log): `full-build.yml` builds with `docker buildx build` and the
  `type=gha` cache (scope `image`), which reuses the tooling layer of the
  `Dockerfile` (the DNF, pip and collection installs); a second layer runs the
  package tasks of the role at image build time
  (`docker/mailserver-packages.sh`, `mailserver_image_build`), so the
  container start finds the packages in place. The full build passes on it.
  Open: read a build log for CACHED on the package layer and compare the time
  of the whole run, and add the scheduled job without the cache, so the
  fresh-server path stays tested.
- [x] Lint passes on `feature/release-2.8`: `16257961e` and `576452c27` (read
  in `lint.json`). The run on `90573062d` had failed in markdownlint (MD013, a
  line over 400 characters in `TODO.md` and `todo/release.md`; wrapped).
  Earlier findings (textlint `Pdf`, ansible-lint role lookup of
  `docker/playbook.yml`, hadolint DL4006) were fixed in 5b173bf60, a19b58493
  and f055b125d.
- [x] The lint and log publishing of `feature/kolab` is ported (775654987):
  `tests/split_lint_log.py`, `tests/ci_log_to_json.py`,
  `tests/ci_log_layout.sh`, `tests/publish_ci_log.sh` and `linter.yml`.
- [x] Full build workflow (`.github/workflows/full-build.yml`,
  `tests/container_deploy.sh`, `tests/extra_vars.yml`). Runs so far, each one
  task further:
  `90573062d` failed at `Install packages` (PowerDNS master packages are
  signed with 0xFD380FBB, the repository entries listed 0xCBC8B383; fixed in
  `16257961e`);
  `16257961e` (run 50194724253) failed at `Install PHP 7.4 packages`
  (`phpunit7` needs PHP 8.2 or newer, which `php:remi-7.4` filters out; it and
  `php-horde-Horde-Test` were removed from `files/dnf/php74.txt` in
  `a64f62903`);
  `576452c27` (deploy log pasted by the owner, 6 minutes of role time) passed
  `Install packages` and `Install PHP 7.4 packages` (a dry run of the whole
  list found nothing else) and failed at `Install EL7 packages`: the
  repository `epel-el7` at `dl.fedoraproject.org/pub/epel/7` is gone (EPEL 7 is
  archived). Nothing in the role uses its packages (`wiredtiger`,
  `wiredtiger-devel`, `getmail`; PostfixAdmin uses fetchmail, MongoDB comes
  from its own repository), so the task, the repository entry and
  `files/dnf/el7.txt` are removed (`8a5809890`).
  That run (deploy log pasted by the owner, 17 minutes) passed 41 tasks, among
  them `Install packages`, `Install PHP 7.4 packages` and `Install PEAR
  packages`, and failed at `Download as-is executables`: the URL
  `quentinsf/IMAPdedup/raw/master/imapdedup.py` answers 404 because the script
  moved to `src/imapdedup/imapdedup.py`. Instead of the URL,
  the role installs `imapdedup` (not pinned, like `feature/kolab`) from PyPI
  into the virtual environment `/opt/mailserver/venv` (python3.12; the
  current version needs Python 3.10 or newer, the system has 3.6), as `feature/kolab` already does: tasks in
  `tasks/packages.yml`, list in `files/python/requirements-imapdedup.txt`,
  `python3.12` and `python3.12-pip` in `files/dnf/base.txt`, links
  `/usr/local/bin/imapdedup` and `imapdedup.py` (the cron job keeps the old
  name). The same paths keep the upgrade to 3.0 free of file-to-link
  conflicts. Run on `02871e244` (deploy log pasted by the owner, 392 s of role
  time): the venv, the requirements file and both links worked (`changed`),
  the role ran 30 tasks and failed at `Create OS users` for the second user:
  `groups: "{{ 'wheel' if item.name == mailserver_admin_user }}"` has no
  else branch, and ansible-core 2.19 and newer refuse the undefined result
  ("Type 'Undefined' is unsupported for variable storage"). Fixed with
  `else omit` in `tasks/os.yml`; the same missing else in the comment prefix
  of `dovecot.yml`, `dmarc.yml` and `dkim.yml` got `else ''`. Run on `9f4969852` (693 s of
  role time before the failure): `Create OS users` now
  failed with "append is True but all of the following are missing: groups",
  because `append: yes` stayed for the users without `groups`. Fixed as in
  `feature/kolab`: `append` is `true` for the admin and `omit` for the others.
  Not run. In this run `Set up Remi repository` took about 6.5 minutes again
  (about 30 seconds in the first runs); `rpms.remirepo.net` is slow from the
  runners, a mirror or a cache of that RPM is a candidate. The task
  `Set up Remi repository` took about 10 of the 17 minutes in that run (the
  earlier run took 30 seconds): a slow mirror or the remirepo host, to watch.
  Later fixes, each read in the log: the default `ssl.conf` of mod_ssl needs
  `localhost.crt` and `localhost.key` (links to the real files), Razor
  registration retries, the WebDAV and VPN vhosts log in through PAM
  (`mod_authnz_external` was never loaded), amavisd reads the SpamAssassin
  rules and the ClamAV database (0700 and 0600 files from a strict umask),
  the port checks of the container test wait up to 30 s, and the runner
  loads the WireGuard module. Done: the full build of `8ab649272`
  (run 50541466983, 21:57 UTC) passes with ok=1049, failed=0, the ports 25,
  587 and 993 and the certificate answer, and `wg-quick@wg0` starts.
- [x] Verified `tests.yml` on `feature/release-2.8`: run 50553741302 on
  `618ca1397` reported success in all eight published suite reports. The
  `backup-before-deploy` error was expected: the test verified that the run
  stopped before any service was stopped (`failed=0`, `rescued=1`).
- [x] `libselinux-utils` in `files/dnf/controller.txt` (91b955dba): the full
  build got past the first task `Check SELinux status` that failed in the
  baseline probe of `feature/kolab`.
- [x] `python-ldap` and the build headers in the controller requirements: the
  image build step passed in the full build.
- [ ] Check the guesses of `tests/container_deploy.sh` against a run that gets
  further: the services (`mariadb`, `postfix`, `dovecot`, `httpd`), the ports
  (25, 587, 993), the certificate path under `/etc/letsencrypt/live`, and the
  DNS-01 validation of Pebble against the PowerDNS of the container
  (`public_dns: true`). Run 50541466983 confirmed the ports and the
  certificate (`port 25, 587, 993: ok`, `certificate: ok`). The log of run
  50621198163 (`e0b39d2c9`, 2026-12-20) confirms the services (`mariadb`,
  `postfix`, `dovecot`, `httpd`, `fail2ban`, `opendkim`, `opendmarc`: ok) and
  the volume. The DNS-01 validation is not read yet. That run took 40
  minutes: `Generate OpenSSL DHParam` ran from about 331 s to about 1775 s of
  the 2016 s of role time (the other run of the same commit took 15.5
  minutes); a candidate is a smaller or pre-made DH parameter file in the
  image. The journal of that run also has `amavis` errors, `Redis error:
  Can't connect to a redis server 127.0.0.1:6379` (12:29:32 UTC), not looked
  into.
- [x] Decision: keep Super-Linter v5 for 2.8.0 and defer the upgrade. The
  per-linter reports (`lint/index.json` and `lint/linters/`) remain empty;
  do not change the lint workflow for this release.
- [x] The full build and `feature/kolab` both publish to
  `container/container.json` on `ci-results`, so the log of one can replace the
  log of the other. Decision (owner, 2026-12-20): the path stays; it does not
  carry the branch. The report names the branch, the commit and the run in its
  metadata, and every `ci-results` commit header names the branch, so a reader
  uses a log only when it names the branch and the commit (as the resume
  prompt in `TODO.md` says). The log of one branch still replaces the log of
  the other on the next publish; a path per branch would change the layout
  rule of `AGENTS.md`, `tests/ci_log_layout.sh` and its test, and was not
  chosen.
- [x] `tests/test_boolean_switches.py` (2026-12-20): every use of `public_dns`,
  `reset`, `production`, `forgotten_mariadb_root_password`,
  `mailserver_container`, `wireguard_internet` and `wireguard_print_qr_codes`
  in `tasks/`, `handlers/` and `templates/` has the `bool` filter, and none is
  compared with a string. Run locally: 3 tests pass, black, isort and pylint
  are clean; the unit job of CI is not read yet.
- [x] Read the CI of the head commit of `feature/release-2.8`
  (`tests.yml`, lint and the full build). The VPN routing test is blocking
  since `e38addabf` and has never run on this branch; the lint comments and
  `noqa` lines of `393db0738` were checked with the connector's `ansible-lint`
  only, not with super-linter. Read on 2026-12-20 for `14308d48f`: the full build
  (runs 50579565710 and 50579569422), the ACME test, the unit tests, the six
  systemd tests, the VPN routing test (blocking) and DevSkim are green; the
  push lint (run 50579565609) is green; the pull request lint (run
  50579569438) is red with four findings, read in `lint/super-linter.json`:
  black (`tests/test_wireguard_keys.py`), shellcheck SC2043
  (`tests/container_deploy.sh` line 272), markdownlint MD013 (`CHANGELOG.md`
  line 19) and textlint terminology (`CHANGELOG.md`, "command-line"). All four
  are fixed in `a54f32f70`. Read on 2026-12-20 for `e0b39d2c9` (22 check
  runs, job results only, not the logs): both lint runs (50621194157 on the
  push, 50621198084 on the pull request), every job of `tests.yml` (run
  50621198139, among them the VPN routing test), both full builds (50621194056
  in 15.5 minutes, 50621198163 in 40 minutes) with their ACME tests, DevSkim
  and the `ci-results` publishing are green. Why the push lint and the pull
  request lint disagreed on `14308d48f` is not known; they agree now. The two
  full builds differ much in time (slow `repo.powerdns.com` in the log of the
  first run), the cause of the second is not read.
- [x] `tests/test_firewall_entry.py` (2026-12-20): the firewall entry of the
  container (`tasks/firewall.yml`) renders `1234/tcp` and `5000-5100/udp` to
  a `<port>` entry and a name like `https` or `smtp-submission` to a
  `<service>` entry; the task runs only with `mailserver_container`. The
  `feature/kolab` branch has the same task (renamed variable) and no test, so
  the test is new. Run locally: 6 tests pass, black and pylint are clean; the
  unit job of CI is not read yet. The flags of the backup unit template are
  covered by `tests/backup_templates.yml` (not read in CI yet).
