# Detail: AGENTS.md reads ai-agent-config first

Detail of the first closed item of the cleanup list in [instructions](instructions.md). The item is counted there, not here; this file has no marks.

State: closed by owner decision on 2026-11-30, without proof for the files in the last list below.

Done so far:

- `AGENTS.md` reads `ai-agent-config` first and lists the local overrides, which win.
- Copies of shared rules removed from `AGENTS.md`, the index (d2d7259), `memory/MEMORY.md` (134776d), `README.md` (d43bdf5) and the two `TODO.md` links of `README.md`.
- `AGENTS.md` read back at the head of 2026-11-29 and holds this order.

CI evidence:

- CI of d2d7259 green (push run, lint.log read in part).
- CI of 134776d and d43bdf5 accepted by the owner (2026-11-29) as proven by the green checks of the pull request head (16 checks started 13:36 UTC after 8636328: lint, five test jobs, executable check, DevSkim, log publication); their own runs could not be read.
- CI of 018c823 read on 2026-11-30 from `ci-results` (pull request test run 46307239608, push lint run 46307235597): lint success with no failed linter and Checkov 0 failed, `test-unit.log` 14 tests OK, `test-backups.log` `ok=16 failed=0` with every assertion passed, `test-role.log` success (its recap excerpt is empty), `test-users.log` and `test-backups-functional.log` not read.
- f340373 has no logs on `ci-results`; accepted by the owner (2026-11-30) as proven by the green checks of the later pull request head cc29891 (all 12 checks green).
- CI of ba889a5 (the split of this file): 14 of 15 checks green when read, the executable check on the push run still running; lint success, `test-unit.log` 14 tests OK.

References to the deleted status files:

- f340373 removed the dangling ones from `AGENTS.md` (the rule for test gaps names the tests category file of the status files; the override bullet says the deleting commit removes it) and from `memory/MEMORY.md`.
- Read without a reference: `README.md` (only its section that is deleted with the index links to `TODO.md`), `RELEASING.md`, `linter.yml`, `tests.yml`, `tests/check_links.py`, `tests/test_check_links.py`, `.github/linters/.ansible-lint.yml` and `.codespellrc`.
- Guard: `test_repository_links_resolve` in the `unit` job fails when any Markdown file still links to `TODO.md` or `todo/` after their deletion (code spans are not checked), so the deleting commit must remove the `README.md` section.

Sync with `ai-agent-config` (2026-11-29, 018c823):

- `tests/check_links.py` and `tests/mask_log.sh` have the same blob IDs as the canonical `helpers/` files; `tests/publish_ci_log.sh` differs only by tab indentation (recorded in `AGENTS.md`).
- The rules for the memory file, for permanent owner instructions and the opening 'check the CI first' sentence left `AGENTS.md` as copies of shared rules, and the merge-to-`main` rule moved into the local overrides.
- Not taken (owner delegated the choice; `linter.yml` repairs modes and line endings itself): the changelog scripts, `scripts/fix-exec-perms.sh`, `scripts/sync-helpers.sh` and the `changelog-check` and `exec-permissions` workflows of the canonical sync list.

Not verified (closed without proof): `tasks/`, `templates/`, `files/`, `handlers/`, `defaults/`, `vars/`, `meta/`, `Dockerfile`, `.travis.yml`, `devskim.yml`, `release.yml`, the other linter configs, the other files in `tests/` and `ai-agent-config` were not read for plain-text mentions of `TODO.md` or `todo/` (the code search does not cover this branch). The `unit` job guard fails when a Markdown file still links to the deleted files, which covers links but not plain-text mentions.
