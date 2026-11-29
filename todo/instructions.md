# Instructions: instruction cleanup and agent files

[Index](../TODO.md)

## Instruction cleanup

- [x] copies of shared rules removed from `AGENTS.md` (2cc2922); `AGENTS.md` rules added: CI test per change, work-status files, lint log fix (9a9ae0f), test order (bd51374), terse and truncation rule (b7e2b79)
- [x] decided: the status files are deleted before the merge; the `AGENTS.md` rule matches
- [x] the four workflows hold no copies of shared rules
- [x] owner rules of 2026-11-27: the marks stay in the index (the shared rule also puts them there); the commit-carries-its-update rule is the shared one
- [ ] read comments in tasks, templates, scripts for copies of shared rules (not read)
- [ ] in progress: `AGENTS.md` reads `ai-agent-config` first and lists the local overrides, which win; copies of shared rules removed from `AGENTS.md`, the index (d2d7259), `memory/MEMORY.md` (134776d), `README.md` (d43bdf5) and the two `TODO.md` links of `README.md`; `AGENTS.md` read back at the head of 2026-11-29 and holds this order; CI of d2d7259 green (push run, lint.log read in part); CI of 134776d and d43bdf5 accepted by the owner (2026-11-29) as proven by the green checks of the pull request head (16 checks started 13:36 UTC after 8636328: lint, five test jobs, executable check, DevSkim, log publication); their own runs could not be read; references to the deleted status files: f340373 removed the dangling ones from `AGENTS.md` (the rule for test gaps names the tests category file of the status files; the override bullet says the deleting commit removes it) and from `memory/MEMORY.md`; read without a reference: `README.md` (only its section that is deleted with the index links to `TODO.md`), `RELEASING.md`, `linter.yml`, `tests.yml`, `tests/check_links.py`, `tests/test_check_links.py`, `.github/linters/.ansible-lint.yml` and `.codespellrc`; guard: `test_repository_links_resolve` in the `unit` job fails when any Markdown file still links to `TODO.md` or `todo/` after their deletion (code spans are not checked), so the deleting commit must remove the `README.md` section; missing: `tasks/`, `templates/`, `files/`, `handlers/`, `defaults/`, `vars/`, `meta/`, `Dockerfile`, `.travis.yml`, `devskim.yml`, `release.yml`, the other linter configs, the other files in `tests/` and `ai-agent-config` were not read for plain-text mentions of `TODO.md` or `todo/` (the code search does not cover this branch); CI of f340373 unread
- [ ] in progress: timestamps in every message (used since 2026-11-28) and a completion email report (shared rules); missing: the report is not sent yet, it needs approval at the send gate

## Agent instructions

- [x] `AGENTS.md` points to `ai-agent-config` and lists this repository's rules
- [x] decided: squash a branch into one commit before the merge; remove the status files before the merge
- [x] `memory/MEMORY.md` holds lessons, tool notes, owner decisions; `AGENTS.md` points to it (9a92cab); owner (2026-11-27): all AI instructions including the memory file stay and go to `main` with the Kolab release; only the status files are deleted
- [x] terse and truncation rule recorded here (`AGENTS.md`, memory) and merged in `ai-agent-config` (PR #15)
- [x] generic memory lessons (terms `NATURAL_LANGUAGE` rejects) in the shared memory of `ai-agent-config`, only for repositories running Super-Linter defaults: five lessons, PR #18 merged (b84aaa9; 19,001 bytes); checks of the PR head green; the run on `main` not read
- [x] status files split by category under the shared rule (PR #16, 75a8b76), 8b6a5af: index with counts plus nine files in `todo/`; read back whole (ends complete, sizes 0.3 to 6.2 KB), every mark recounted (counts matched), CI of 8b6a5af green (16 checks); `AGENTS.md` and `memory/MEMORY.md` carry the corrected 30 KB limit
- [x] `instructions/all-agents.instructions.md` split in `ai-agent-config` (PR #17, d2147a0): entry file 8.9 KB plus six section files, 35,255 bytes in total = original 32,066 plus added headers and links (checked); checks of the PR head green (Super-Linter, regression tests, CodeQL); the run on `main` not read. A first commit lost the cut-off tail; restored from the full text
