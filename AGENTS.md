# Agent instructions

This file is for every AI agent that works in this repository, whatever its product or name.

## Order of reading

1. Read the canonical instructions in [suhancz/ai-agent-config](https://github.com/suhancz/ai-agent-config) first: its root [AGENTS.md](https://github.com/suhancz/ai-agent-config/blob/main/AGENTS.md), then the policy links that apply.
2. Then read this file. On a conflict, the rule under "Local overrides" wins.

What the shared instructions define is not repeated here. Do not add copies, and remove any you find. Add a rule here only when it is specific to this repository or is a local override with its reason.

## Local overrides

- Status files: `TODO.md` and `todo/` stay until the last commit before the merge, then are deleted together. Reason: the draft PR is already open.
- Tests: run them only in the CI containers (AlmaLinux 8, `.github/workflows/tests.yml`), not on the agent's machine. Add new tests there.
- Merge: no merge into `main` and no release until every item is solved; a release candidate (`-rc.N` set in `VERSION`) is the only exception. Reason: owner decision.

## Rules of this repository

- Check the CI first and fix what is red before new work. The test logs are on the `ci-results` branch (`test-users.log`, `test-role.log`, `test-unit.log`, `test-backups.log`, `test-backups-functional.log`), the `Super-Linter` log is `lint.log` on the `ci-lint-results` branch. Its first lines state the result, the linted commit (it must be the commit you pushed) and the event. The excerpt shows only the first 300 matching lines and warnings fill it, so look for errors of every linter in the full log below it, and say so when the log is cut off before the failure.
- Read [memory/MEMORY.md](memory/MEMORY.md) before you write. Record every new lesson of this repository there, in the same commit as the change that taught it. This file and the memory file go to `main` with the Kolab release; only the status files are deleted.
- High priority: every change of what the server does needs a CI test in the same commit (a new or extended test in `.github/workflows/tests.yml` or in the converge workflow). Before each commit name the functionality it changes and the test that covers it. If no test covers it, add one; if that is not possible yet, say so in the commit message, add the gap to `todo/tests.md` and tell the user.
- Order of the tests (owner, 2026-11-27): all other items first, easiest first, each with its own individual test. Backup and restore tests against the full deployment come only after a full deployment is possible, which needs every other item done. Until then keep the individual tests (templates, name derivation, unit tests, syntax check, backup test with dummy services).
- Never pin the version of a tool, an action, a collection or a package. Always use the latest, and use the canonical (current) names of modules and collections.
- Line endings are LF everywhere (`.gitattributes`). The lint workflow repairs them and the executable modes with a bot commit.
- Fixes are allowed on the branch they fix: what only `main` has goes to a separate branch and PR against `main`; what is in neither branch goes to the owner as instructions (a Bash one-liner for the server).
- When the owner gives a permanent instruction for this repository, add it to this file or to the status files in the same task.
- Name files after what they do.
- Read `README.md` for the role variables and keep it current when behaviour changes.
