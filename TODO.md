# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 50, in progress 19, to do 78 (147 in total)
- Categories: done 0, in progress 8, not started 2

## Goal

Kolab role complete and releasable as 3.0.0: tested backups and restore, no copies of shared rules in the instructions, green CI, owner items in the category files.

## Current state

- Head before this commit: 18f8388 (bot commit: modes of the two WireGuard templates and `tests/check_links.py`), on 470b23a (shebang rule, link check, readme, status files), on 403683b (status links removed from the readme). Earlier: d43bdf5 (copy sentence removed), 134776d (`memory/MEMORY.md` cleaned), d2d7259 (`AGENTS.md` reads `ai-agent-config` first, local overrides), 916f542, 161f104 (port rename closed), 52c00e6 (firewall variable renamed, syntax check fails on warnings), 0dc4576, 257a908, 00b2209, 55b9ac6, 7daafac, 8b6a5af (split into index and `todo/`). Branch not behind `main`.
- This commit: fixes the wording of the lint failure of 18f8388. Open: the `BASH` and `SHELL_SHFMT` errors of that run (log cut off; probably the two `.sh.j2` WireGuard templates, now 100755 because they have a shebang) and the deletion of `.github/executable-files.txt`. The bot push of 18f8388 started no tests; this commit starts them. CI of this commit unread.
- CI of 18f8388 (2026-11-29, run started by the repair job): `Check executable permissions` green; lint failed: `NATURAL_LANGUAGE` rejected the two-word form of filename in this file and in `todo/lint.md` (fixed here), `BASH` and `SHELL_SHFMT` errors unread, Checkov 0 failed, two known ignored Ansible findings; no test job ran. CI of 403683b: five test jobs, DevSkim and the executable check green; the lint job failed on two other terms (fixed in 470b23a). CI of d2d7259 (push run): all jobs green, including the lint job; `lint.log` named d2d7259 and said success, read in part (cut off): two known ignored Ansible findings, Checkov 0 failed. CI of 134776d and d43bdf5: replaced by the next push, no log read. CI of 916f542 and 161f104: job status only, logs not read. Details in the CI file.
- Backups pass only with dummy services; the ten services that failed on the server built from `main` are not yet shown fixed on a server. In progress, not working.
- `main`: Dovecot and Horde backup fixes merged as #66 (2.6.3, 2f56b83). `ai-agent-config`: PRs #15 to #19, #22 and #23 merged; its `main` was green at b6edb96 (lint and tests read), the run of 91691cc is unread.

## Categories

State in progress, done 4, in progress 0, to do 17:
[tests: a CI test per change, area tests](todo/tests.md)

State in progress, done 7, in progress 1, to do 4:
[ci: CI first, test containers, timeouts](todo/ci.md)

State in progress, done 3, in progress 3, to do 3:
[recent CI and lint follow-ups](todo/recent-ci.md)

State in progress, done 14, in progress 3, to do 11:
[lint: Super-Linter, wording, pins, Trivy, modules, executables](todo/lint.md)

State in progress, done 6, in progress 9, to do 6:
[backups: Kolab backup and restore](todo/backups.md)

State in progress, done 3, in progress 1, to do 7:
[release: release 3.0 and the merge](todo/release.md)

State not started, done 0, in progress 0, to do 9:
[migration: Horde to Kolab in place, redirects](todo/migration.md)

State in progress, done 2, in progress 0, to do 14:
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
