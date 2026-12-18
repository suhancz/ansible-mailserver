# CI and tests

[Index](../TODO.md)

Results are read from the branch `ci-results` (masked JSON logs).

- [x] Lint passes on `c93604e6a`: the lint job succeeded and no linter reported findings (`lint.json` on `ci-results`). The earlier findings (textlint `Pdf`, ansible-lint role lookup of `docker/playbook.yml`, hadolint DL4006) are fixed in 5b173bf60, a19b58493 and f055b125d.
- [x] The lint and log publishing of `feature/kolab` is ported (775654987): `tests/split_lint_log.py`, `tests/ci_log_to_json.py`, `tests/ci_log_layout.sh`, `tests/publish_ci_log.sh` and `linter.yml`. `lint.json` was published for 775654987, 91b955dba and c93604e6a.
- [ ] in progress: full build workflow (`.github/workflows/full-build.yml`, `tests/container_deploy.sh`, `tests/extra_vars.yml`), pushed in c93604e6a, never run. Done when `container/container.json` on `ci-results` names `feature/release-2.8` and the run passes.
- [ ] in progress: `tests.yml` on `feature/release-2.8`. No log of this branch is read; the `systemd/` and `unit/` logs on `ci-results` are from `feature/kolab` (b7e555534). Done when logs of this branch pass.
- [ ] in progress: `libselinux-utils` in `files/dnf/controller.txt` (91b955dba). The baseline probe of `feature/kolab` failed at the first task `Check SELinux status` (`getenforce` missing in the minimal image). Done when the full build gets past that task.
- [ ] in progress: `python-ldap` is in `files/python/requirements-controller.txt` and needs `openldap-devel` and `cyrus-sasl-devel` (in `controller.txt`). Done when the image build step passes.
- [ ] Check the guesses of `tests/container_deploy.sh` against the first run: the services (`mariadb`, `postfix`, `dovecot`, `httpd`), the ports (25, 587, 993), the certificate path under `/etc/letsencrypt/live`, and the DNS-01 validation of Pebble against the PowerDNS of the container (`public_dns: "yes"`).
- [ ] Decision: Super-Linter is v5 here; `feature/kolab` uses the latest. With v5 there are no worker results, so `lint/index.json` and `lint/linters/` are empty. Moving to the latest may show new findings in the 2.x code.
