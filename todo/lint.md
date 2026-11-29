# Lint: Super-Linter, wording, pins, Trivy, modules, executables

[Index](../TODO.md)

## Super-Linter log and findings

Owner rule (2026-11-27): when the linter fails, read [lint.log](https://github.com/suhancz/ansible-mailserver/blob/ci-results/lint.log) on `ci-results` and fix the findings at their cause on the same branch, unasked. Check the linted commit in the first lines is the pushed one, look for errors of every linter in the full log (the excerpt at the top lists the checked files, then the failed linters and result lines, with other findings and warnings last), say when the log is cut before the failure, never hide a finding with an ignore unless the owner decided, reread after every fix. Also in `AGENTS.md` (9a9ae0f).

Items marked "closed by owner decision" were closed on 2026-11-29 without CI or server proof; the text says what was not verified.

- [x] the lint job published the masked `lint.log` on `ci-lint-results` until the move below (seen up to b7e2b79); that branch keeps only the latest log (one commit), so older logs cannot be read; the branch stays for them
- [x] move of `lint.log` to `ci-results` (0506d8c, fix 37c329e, 2026-11-29): `tests/publish_ci_log.sh` is a copy of `helpers/publish-ci-log.sh` of `ai-agent-config` at c9ff99b, indented with tabs because `shfmt` v3.14.1 failed on the two-space original in the lint of c883174; `report-lint` of `linter.yml` and `report` of `tests.yml` add their logs through it, so the branch keeps its history and no workflow force-pushes any more; `AGENTS.md` and `memory/MEMORY.md` updated; verified on d0fde04: `lint.log` on `ci-results` says success for the linted commit d0fde04, the failed-linter section is empty, `SHELL_SHFMT` and every other linter linted successfully, the checked files exit 0 including `shfmt`; `test-unit.log` says success for d0fde04 with 14 tests OK; the branch history holds the lint and test commits of c883174, 37c329e, d1e7ca9 and d0fde04; all 12 checks of the pull request head green (run 46305091317 tests, run 46305091343 lint)
- [x] tab or spaces for the copy of the helper (owner delegated the choice, 2026-11-29): keep the tab copy; the canonical repository does not run `shfmt`, and a space rule in `.editorconfig` would make `tests/mask_log.sh` fail; recorded in `AGENTS.md` and `memory/MEMORY.md`; the canonical file is unchanged
- [ ] add the CI check of `ai-agent-config` that fails when a workflow has no step that calls the publishing helper
- [ ] publish the logs of `release.yml` (`releases/<version>.log`) and `devskim.yml` (`workflows/<workflow-name>.log`) on `ci-results`
- [x] failures read and fixed: c57b4b9 (CHECKOV, NATURAL_LANGUAGE: `ssl` and `bash` in the old file, now code span and `Bash`); 5fa138a (`args[module]` for `modification_format` in `tests/backups_functional.yml` line 163; `file name` in `AGENTS.md`; `lint rule` in the old file; all fixed in bd51374); bd51374 (`linter warning` twice; fixed in 1a3f230); 95c24ca (the CI job name in plain words, twice; fixed in 9a92cab, memory file records it)
- [x] heads of `lint.log` of 9a92cab and 5c491b8 read: success, linted commit as pushed, Checkov 3.3.19 (3.4.11 available) with 0 failed (60, 164, 11 passed), only the two known ignored Ansible warnings, Python 3.14 (in `memory/MEMORY.md`)
- [x] versions of the linters under `latest` resolved from the header of the `lint.log` of d0fde04 (Super-Linter 9.0.0; `ansible-lint` 26.8.0, `shfmt` v3.14.1, `shellcheck` 0.11.0, `yamllint` 1.38.0, `Checkov` 3.3.19 and the others) and recorded in `memory/MEMORY.md` (018c823)
- [x] Checkov follow-up of c57b4b9: finding did not return (0 failed in 5fa138a, bd51374, 9a92cab, 5c491b8); probable cause a fake password in `tests/backup_templates.yml` (replaced in 647bee6); exact rule and file unknown (log overwritten, connector cannot read run logs); closed as not reproducible
- [x] lint of 18f8388 read: it failed on `NATURAL_LANGUAGE` (fixed) and on `BASH` and `SHELL_SHFMT` errors; verified closed by the [PR lint run for a069164](https://github.com/suhancz/ansible-mailserver/actions/runs/46265253243): no failed linters, `meta/main.yml` and both WireGuard `.sh.j2` templates exit 0 (403683b failed on two other terms, fixed in 470b23a; 52c00e6: success, Checkov 0 failed)
- [x] Ansible linter cannot find role `ansible_mailserver` for `tests/role_syntax.yml`; ignored as `syntax-check[specific]` in `.ansible-lint-ignore`
- [x] NATURAL_LANGUAGE wording for Markdown: `Ansible` (not all capitals), `EditorConfig`, `filename`, `filenames`, `hostnames`, `linter rule`, `linting warning`, `Bash`, `codebase` or the lint job; tool and linter names as code spans; quote a rejected term only inside a code span
- [x] line endings pass (e730605); editorconfig-checker passes (eacf254, cb9e339)
- [x] owner decisions: Prettier ran once via the Super-Linter fixer (workflow `prettier-fix-yaml.yml` added in 7d4c2d4, bot commit 652bb7a, deleted in e2471bf); Trivy ignores the three Dockerfile findings like Checkov (`.trivyignore`, 7d4c2d4)
- [x] closed by owner decision: the excerpt at the top of `lint.log`; a069164 added a checked-files section and per-linter result lines to `linter.yml`; the `lint.log` of d0fde04 now shows the checked-files section first, an empty failed-linter section, the result lines and the other findings with the warnings last
- [ ] add indentation and trailing whitespace rules to `.editorconfig` after checking existing files (note: a `shfmt` indentation rule for shell files must keep tabs, see `memory/MEMORY.md`)
- [x] closed by owner decision: `AIX` in `meta/main.yml` platforms (ignored as `schema[meta]`), `min_ansible_version` 2.9, other aliases (`user:`, `db:`, `daemon-reload`); only known: `meta/main.yml` passes yamllint and Prettier in the a069164 run, the other points were not rechecked
- [x] closed by owner decision: yamllint warnings (line length over 80, braces spacing, indentation of `defaults/main.yml` and flow-style items in `tasks/backups/main.yml`); the a069164 run reported no failed linters, the warnings were not triaged; Prettier decides style, whether `.yamllint` should follow Prettier stays undecided; follow-up 2026-11-30: the three line-length warnings of `tests/kolab_aliases.yml` (lines 18, 37 and 53, 95 characters each) are fixed in 005c539 by moving the path of `include_tasks` under a `file:` key; verified: the pull request `lint.log` of 005c539 (run 46320954000) says success, the linted commit is the pushed one, the failed-linter section is empty and the excerpt lists no yamllint warning; `test-kolab-aliases.log` of 005c539 says success with `ok=9 failed=0` and all three plays passed; the connector cut the full logs off, so only their excerpts were read, and the other yamllint warnings stay untriaged
- [x] `ansible-core` warned `Found variable using reserved name 'port'` for five tasks (`tasks/dns/main.yml`, `tasks/misc/ftp.yml`, `tasks/httpd/main.yml`, `tasks/mail/postfix.yml`, `tasks/wireguard/main.yml`; seen in `test-role.log` of 257a908); renamed to `mailserver_firewall_port` in `tasks/security/firewall.yml` and its five callers (52c00e6), the `# noqa var-naming[no-reserved]` comments removed (they only silenced `ansible-lint`); the `role` test of `tests.yml` fails on any `WARNING` line; green on 52c00e6: `test-role.log` has no warning and the `grep` ran, `lint.log` shows no `var-naming` finding; not run on a server

## Never pin tool versions

Owner decision (2026-11-27): keep `latest` and adjust the linters when a new version needs it; this holds for `ai-agent-config` too (it overrides its older pinned-image policy).

- [x] workflows (actions at `@main`, Super-Linter `@latest`, `ansible-core` and `Unidecode` unpinned, zizmor `unpinned-uses` off in `.github/linters/zizmor.yml`) and collections in `collections/requirements.yml`; latest `ansible-core` needs Python 3.12, so the test containers install `python3.12` as interpreter (ran with `ansible-core` 2.21.6): the role is not tested with the EL8 platform Python 3.6; the systemd container uses `quay.io/almalinuxorg/8-init:latest`
- [x] `ai-agent-config` on `latest`: PR #19 merged (29bd253): workflow `super-linter/super-linter@latest`, the linting-before-push rule and its memory; its 12 checks were green (Super-Linter, regression tests, CodeQL); the run on its `main` not read
- [ ] look for other pins in tasks (Git checkout `version:`, package versions); newest collections may break old tasks, read the first full run
- [ ] keep the rule for new workflows, image tags, `pip`, `npm`, collections
- [ ] `main` has `microsoft/DevSkim-Action@v1` (only runner, checkout, upload fixed in #66); this branch uses `@main`; goes away with the merge

## Trivy

- [x] vulnerability scanner off (5fa10ab): database download fails on runners, no dependency manifest; misconfiguration scanner runs
- [ ] switch `vuln` on in `.github/linters/trivy.yaml` once a manifest exists; if its check download still fails, stop running Trivy here (Checkov covers Ansible and workflows)

## Executable files workflow

- [x] `linter.yml` repairs missing modes with a bot commit (first run 78424c1; c883174 and d1e7ca9 for `tests/publish_ci_log.sh`)
- [x] modes follow the shebang rule of `ai-agent-config` (PR #22): every tracked file with a shebang gets 100755, an executable file without one fails; verified: `.github/executable-files.txt` is absent at 00e2987 and the executable permissions check was green on a069164 (the repair job set `templates/wireguard/add-nat-routing.sh.j2`, `templates/wireguard/remove-nat-routing.sh.j2` and `tests/check_links.py` to 100755 in 18f8388); closed by owner decision, not verified: whether templates belong under the rule, and the readme and `linter.yml` updates
- [x] closed by owner decision: `tests/check_links.py` and `tests/test_check_links.py` copied from `ai-agent-config`, run by the `unit` job; all five test jobs were green on a069164; read on 2026-11-29: `tests/test_check_links.py` is found by `unittest discover -s tests` and its `test_repository_links_resolve` checks every relative Markdown link of this repository (`test-unit.log` of f817394 and d0fde04 shows it passing), so the job fails if a link to `TODO.md` or `todo/` outlives their deletion; the `lint.log` of d0fde04 shows `PYTHON_BLACK`, `PYTHON_PYLINT`, `PYTHON_ISORT` and `PYTHON_MYPY` linted successfully

## Canonical module names

- [x] `mysql_db`, `mysql_user`, `mysql_query`, `collections/requirements.yml`, `meta/main.yml` use `ansible.mysql` (`fqcn[canonical]` was real, 20 tasks)
- [ ] `ansible.mysql` 6.0.0 drops MariaDB support for `ansible.mariadb` (`mariadb_db`, `mariadb_user`, `mariadb_query`); plan the move before it arrives (CI of 257a908 installed 5.2.1, the newest it found)
- [ ] check `ansible.posix`, `community.general`, `community.crypto`, `community.dns` for renames or deprecated redirects in the next lint log (CI of 257a908 installed 2.2.2, 14.0.1, 3.6.0 and 4.3.1; the syntax check printed no deprecation warning)
