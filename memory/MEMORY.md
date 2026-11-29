# Memory of this repository

Durable, non-sensitive lessons and decisions for every agent that works on this repository. Read it together with `AGENTS.md`, and record a new lesson here in the same commit as the change that taught it. Keep the entries short. The shared rules of `ai-agent-config` apply as well, and generic lessons also belong in its shared memory.

## Lessons from linter outputs

- `yamllint` only warns here (indentation of `defaults/main.yml` and of flow-style items), and `Prettier` decides the YAML style (one bot commit formatted 26 files), so do not fix these warnings by hand
- `ansible-lint` reports two known ignored warnings: `schema[meta]` for the platform `AIX` in `meta/main.yml`, and `syntax-check[specific]` for `tests/role_syntax.yml`, which is listed in `.ansible-lint-ignore`
- `Checkov` and `Trivy` ignore the three Dockerfile findings DS-0001, DS-0002 and DS-0026 by decision of the owner (`.trivyignore` and the `Checkov` configuration); a fake password value in a test template probably triggered `Checkov` once (the exact rule is unknown, the log was overwritten)
- the `ansible-core` syntax check warns when a task variable has a reserved name such as `port`, and the syntax-check job fails on any `WARNING`, so the variable was renamed to `mailserver_firewall_port` (`52c00e6`)
- `Super-Linter` logs a warning that `commitlint` is disabled because no configuration exists; the lint job still succeeds (log of `d2d7259`)
- `shfmt` here has no `.editorconfig` indentation rule, so it wants tabs in shell files (`tests/mask_log.sh` uses them); the canonical `publish-ci-log.sh` uses two spaces because its repository does not run `shfmt`, so `tests/publish_ci_log.sh` is indented with tabs (`37c329e`)
- linter versions under `latest` (log of `d0fde04`, Super-Linter 9.0.0, image of 2026-10-01): `ansible-lint` 26.8.0 on Python 3.14, `shellcheck` 0.11.0, `shfmt` v3.14.1, `yamllint` 1.38.0, `Checkov` 3.3.19 (3.4.11 available), `Prettier` 3.9.8, `codespell` 2.4.3, `Trivy` 0.74.0, `zizmor` 1.30.1, `actionlint` 1.7.12, `gitleaks` v8.30.1, `editorconfig-checker` v4.0.2, `markdownlint` 0.49.1, `textlint` v15.8.0, `Black` 26.5.1, `pylint` 4.0.8, `isort` 9.0.1, `mypy` 2.3.1; read the header of the newest `lint.log` for the current ones
- the excerpt at the top of `lint.log` lists the checked files (`meta/main.yml` and the two WireGuard templates), then the failed linters with their output, the result lines and the other findings with the warnings last, then the full masked log (`linter.yml`, since `a069164`); the first lines name the linted commit, which has to be the commit that was pushed
- the lint job takes about 2 to 6 minutes (the pull request run is the slower one, 6 minutes 3 seconds for `5c491b8`); the limit of 20 minutes is far above

## Notes on the tools

- the work-status file was about 55 KB, came back cut off, and is now an index plus category files; to change a larger file, read all of it from its raw URL at a commit SHA, change only the needed lines and push the complete file
- `lint.log` was on `ci-lint-results` and every run overwrote it (one commit in its history); it is now on `ci-results` next to the test logs, and `tests/publish_ci_log.sh` (copy of the helper of `ai-agent-config`) adds each run as a normal commit, so older runs are read with `git log` and `git show` on that branch; both workflows used a force push before, so two workflows on one branch would have erased each other's files; the file is about 940 KB and the connector cuts it off, so for a cut log the result of the job in the check runs is the proof; the commit message on the branch names the linted commit
- the connector has no tool for workflow runs or for the check runs of a branch: read the status of a pull request from its check runs; the Actions page of a repository could not be fetched either, so the status of a branch such as `main` after a merge stays unread unless a pull request shows it
- the check runs tool only reads the head of the pull request, so the runs of older commits cannot be read; GitHub code search does not cover this branch (a search for a name returns nothing), so read the files to look for references
- a push through the connector resets the Git mode of a script to 100644, so the repair job adds a bot commit with 100755 and starts the lint again; wait for that second run before reading the result

## Decisions of the owner

- `ai-agent-config` runs `Super-Linter` with `latest` too (2026-11-27, PR #19); adjust the linters when a new version needs it
- a release candidate gets a new number whenever a long-term or grouped item is done; fixes are allowed on the branch they fix (2026-11-27)
- back up the Cyrus mail data from a snapshot, without downtime (2026-11-27)
- 2026-11-29: take from `ai-agent-config` only the shared logging helpers, the link check and their tests; the changelog scripts and the `exec-permissions` workflow are not taken because `linter.yml` repairs modes and line endings itself
- 2026-11-29: the `setup-kolab` passwords on the command line in `tasks/kolab/main.yml` stay as they are on `feature/kolab`; it works for the owner and no better way was found now; do not raise it again on this branch and do not put it in the status files; if a linter complains about it, add a narrow exception with the reason that no better way was found now and the current way works
