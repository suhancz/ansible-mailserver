# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 55, in progress 16, to do 76 (147 in total)
- Categories: done 0, in progress 8, not started 2

## Goal

Kolab role complete and releasable as 3.0.0: tested backups and restore, no copies of shared rules in the instructions, green CI, owner items in the category files.

## Current state

- Head before this commit: 7467cf9 (verified removal of `.github/executable-files.txt`), on 00e2987 (current state refresh), on e963038 (index counts), on bb110ad (meta and WireGuard lint coverage recorded in `todo/recent-ci.md`), on a069164 (`linter.yml`: `lint.log` starts with a checked-files section), on f925b12 and 82a923c (status files), on beadd8b (duplicate username and address tests run in CI). Branch not behind `main`.
- CI of a069164 (2026-11-29, pull request run): all 12 checks green, five test jobs, DevSkim, the executable check and the lint job. `lint.log` names a069164, no failed linters, and its checked-files section shows `meta/main.yml` (yamllint, Prettier) and both WireGuard `.sh.j2` templates (shfmt, shellcheck, bash-exec) with exit 0. This closes the `BASH` and `SHELL_SHFMT` errors of the 18f8388 run. CI of beadd8b: `case_dup_name` and `case_dup_address` stopped at the intended checks, the other cases passed. CI of bb110ad, e963038 and this commit unread.
- Verified: `.github/executable-files.txt` is absent from the `.github/` directory at `00e2987`. The excerpt of `lint.log` still has the cut-off warning list; the remaining YAML warnings of the older runs are not triaged ([recent CI](todo/recent-ci.md)).
- Backups pass only with dummy services; the ten services that failed on the server built from `main` are not yet shown fixed on a server. In progress, not working.
- `main`: Dovecot and Horde backup fixes merged as #66 (2.6.3, 2f56b83). `ai-agent-config`: PRs #15 to #19, #22 and #23 merged; its `main` was green at b6edb96 (lint and tests read), the run of 91691cc is unread.

## Categories

State in progress, done 4, in progress 0, to do 17:
[tests: a CI test per change, area tests](todo/tests.md)

State in progress, done 7, in progress 1, to do 4:
[ci: CI first, test containers, timeouts](todo/ci.md)

State in progress, done 6, in progress 0, to do 3:
[recent CI and lint follow-ups](todo/recent-ci.md)

State in progress, done 14, in progress 3, to do 11:
[lint: Super-Linter, wording, pins, Trivy, modules, executables](todo/lint.md)

State in progress, done 6, in progress 9, to do 6:
[backups: Kolab backup and restore](todo/backups.md)

State in progress, done 3, in progress 1, to do 7:
[release: release 3.0 and the merge](todo/release.md)

State not started, done 0, in progress 0, to do 9:
[migration: Horde to Kolab in place, redirects](todo/migration.md)

State in progress, done 4, in progress 0, to do 12:
[addresses: address scheme and username leftovers](todo/addresses.md)

State in progress, done 11, in progress 2, to do 1:
[instructions: instruction cleanup and agent files](todo/instructions.md)

State not started, done 0, in progress 0, to do 6:
[role: items from the start](todo/role.md)

## Decisions of the owner

No open decisions. Decided, and recorded in the category files and in `memory/MEMORY.md`:

- Cyrus mail data backup: take a snapshot and back that up, no downtime ([backups](todo/backups.md))
- tools: `latest` everywhere, adjust the linters when needed, also in `ai-agent-config` ([lint](todo/lint.md))
- long-term items (migration plan, address scheme): finish first; no merge into `main` and no release until every item is solved; release candidates are the exception ([release](todo/release.md))
- marks stay in this index, not in `AGENTS.md` ([instructions](todo/instructions.md))
- 2026-11-28: read `ai-agent-config` first, local overrides in `AGENTS.md` win, no copies of shared rules here ([instructions](todo/instructions.md))

## Working rules of the owner

- keep the non-Horde changes of `main`
- the test order and the local overrides are in `AGENTS.md`

## Resume prompt

In `suhancz/ansible-mailserver`, work on `feature/kolab` (draft PR #65). Read `suhancz/ai-agent-config` first, then `AGENTS.md` (its local overrides win), then this index, then only the category files the task touches, each whole. Read the CI logs of the head commit and close proven in-progress items. Build the full deployment in a container (request 2) only when all else is done, then backup and restore stages 2 and 3. Do not call backups working until a backup and restore ran in CI.
