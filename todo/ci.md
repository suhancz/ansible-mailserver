# CI and tests

[Index](../TODO.md)

Results are read from the branch `ci-results` (masked JSON logs).

- [ ] in progress: lint. The run on `90573062d` failed in markdownlint: MD013
  (line longer than 400 characters) in `TODO.md` line 40 and `todo/release.md`
  line 9; both lines are wrapped now, not run. Done when the lint job passes on
  the commit that carries the fix. Earlier findings (textlint `Pdf`,
  ansible-lint role lookup of `docker/playbook.yml`, hadolint DL4006) were fixed
  in 5b173bf60, a19b58493 and f055b125d; lint passed on `c93604e6a`.
- [x] The lint and log publishing of `feature/kolab` is ported (775654987):
  `tests/split_lint_log.py`, `tests/ci_log_to_json.py`,
  `tests/ci_log_layout.sh`, `tests/publish_ci_log.sh` and `linter.yml`.
  `lint.json` was published for 775654987, 91b955dba, c93604e6a and 90573062d.
- [ ] in progress: full build workflow (`.github/workflows/full-build.yml`,
  `tests/container_deploy.sh`, `tests/extra_vars.yml`). First run on
  `90573062d` (`container/container.json`): the image built, Pebble and the
  container started and the role ran 30 tasks, then failed at `Install
  packages`: the packages of the PowerDNS master repositories are signed with
  0xFD380FBB, but `tasks/packages.yml` listed 0xCBC8B383 ("Public key ... is
  not installed"; the same finding as on `feature/kolab`). Fixed in
  `tasks/packages.yml` (the key of the six repository entries and an `rpm_key`
  task), not run. Done when the full build passes on `feature/release-2.8`.
- [ ] in progress: full build, second run (`16257961e`, run 50194724253): `Install
  packages` passed; the role stopped at `Install PHP 7.4 packages`: `phpunit7`
  needs `php-phpspec-prophecy`, which needs PHP 8.2 or newer, and the module
  `php:remi-7.4` filters that out. Nothing in the role uses `phpunit7`; it and
  `php-horde-Horde-Test` are removed from `files/dnf/php74.txt`, not run. Other
  packages of the list may fail the same way. A temporary dry run (tasks
  `Diagnose the PHP 7.4 package list` and `Show the packages ... cannot be
  installed` in `tasks/packages.yml`, lines with `PHP74` in the log) names every
  package dnf cannot install in one run; remove both tasks before the release.
- [ ] in progress: `tests.yml` on `feature/release-2.8`. No log of this branch
  is read; the `systemd/` and `unit/` logs on `ci-results` are from
  `feature/kolab` (b7e555534). Done when logs of this branch pass.
- [x] `libselinux-utils` in `files/dnf/controller.txt` (91b955dba): the full
  build got past the first task `Check SELinux status` that failed in the
  baseline probe of `feature/kolab` (read in the log of `90573062d`).
- [x] `python-ldap` and the build headers in the controller requirements: the
  image build step passed in the run on `90573062d`.
- [ ] Check the guesses of `tests/container_deploy.sh` against a run that gets
  further: the services (`mariadb`, `postfix`, `dovecot`, `httpd`), the ports
  (25, 587, 993), the certificate path under `/etc/letsencrypt/live`, and the
  DNS-01 validation of Pebble against the PowerDNS of the container
  (`public_dns: "yes"`).
- [ ] Decision: Super-Linter is v5 here; `feature/kolab` uses the latest. With
  v5 there are no worker results, so `lint/index.json` and `lint/linters/` are
  empty. Moving to the latest may show new findings in the 2.x code.
