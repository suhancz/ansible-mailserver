# Agent instructions

This file is for every AI agent that works in this repository, whatever its product or name.

## Order of reading

1. Read the canonical instructions in [suhancz/ai-agent-config](https://github.com/suhancz/ai-agent-config) first: its root [AGENTS.md](https://github.com/suhancz/ai-agent-config/blob/main/AGENTS.md), then the policy links that apply.
2. Then read this file and [memory/MEMORY.md](memory/MEMORY.md). On a conflict, the rule under "Local overrides" wins.

What the shared instructions define is not repeated here. Do not add copies, and remove any you find. Add a rule here only when it is specific to this repository or is a local override with its reason.

## Local overrides

- Status files: `TODO.md` and `todo/` stay until the last commit before the merge, then are deleted together; that commit also removes this bullet. Reason: the draft PR is already open.
- Release: this file and `memory/MEMORY.md` go to `main` with the Kolab release; only the status files are deleted.
- Tests: run them only in the CI containers (AlmaLinux 8, `.github/workflows/tests.yml`), not on the agent's machine. Add new tests there.
- Merge: no merge into `main` and no release until every item is solved; a release candidate (`-rc.N` set in `VERSION`) is the only exception. Reason: owner decision.

## Rules of this repository

- The CI logs are on the `ci-results` branch, in one folder per test category, like the tests are grouped: `unit/`, `systemd/`, `systemd-ssh/`, `container/`, `acme/`, `pdns-recursor/`, `sssd/`, `vpn/`, `postfix-config/`, `manticore-dropin/`, `probes/` and `lint/` (the file has no `test-` prefix: `unit/users.json`, `systemd/backups-functional.json`, `probes/kolab-patches.json`); `lint.json` stays at the top. A new test or probe log gets its folder in `tests/ci_log_layout.sh` (with a case in `tests/test_ci_log_layout.py`) and every report step runs that script before `tests/publish_ci_log.sh`, which adds the logs to the history of the branch. Never publish a log into the root of the branch. Lint logs from before the move are on the `ci-lint-results` branch.
- Executable files (a shebang line, or a script that a workflow or a person starts directly) get the executable bit before the commit (`chmod +x`, or `git update-index --chmod=+x`) whenever the tools allow it. The workflow that commits the missing modes (`Apply the executable mode of files with a shebang`) is only the fallback for tools that cannot set a mode, such as the file connector of the MCP server; do not count on it, and say in the report when a file still needs the bot commit.
- Shared files: `tests/check_links.py`, `tests/mask_log.sh` and `tests/publish_ci_log.sh` are copies of the `helpers/` files of `ai-agent-config`. The only difference is the tab indentation of `publish_ci_log.sh`, which `shfmt` needs here; keep it when you copy the file again.
- High priority: every change of what the server does needs a CI test in the same commit (a new or extended test in `.github/workflows/tests.yml` or in the converge workflow). Before each commit name the functionality it changes and the test that covers it. If no test covers it, add one; if that is not possible yet, say so in the commit message, add the gap to the tests category file of the status files and tell the user.
- Order of the tests (owner, 2026-11-27): all other items first, easiest first, each with its own individual test. Backup and restore tests against the full deployment come only after a full deployment is possible, which needs every other item done. Until then keep the individual tests (templates, name derivation, unit tests, syntax check, backup test with dummy services).
- Never pin the version of a tool, an action, a collection or a package. Always use the latest, and use the canonical (current) names of modules and collections.
- Line endings are LF everywhere (`.gitattributes`). The lint workflow repairs them and the executable modes with a bot commit.
- Fixes are allowed on the branch they fix: what only `main` has goes to a separate branch and PR against `main`; what is in neither branch goes to the owner as instructions (a Bash one-liner for the server).
- Name files after what they do.
- Read `README.md` for the role variables and keep it current when behaviour changes.
- MCP server (mrak): when a task needs something that the MCP tools cannot do (run a linter or formatter, search the code, read another branch, change a file in a small step), do not hand the owner a command to copy and paste. Suggest the extension of the MCP server that does it, with the patch, and use the new tool afterwards. Reason: the owner does not want to be a copy-and-paste proxy for the agent.
- Services (owner, 2026-12-16): every service that the role configures needs two things, for the services that exist and for every new one. (1) Its place in the start order is declared in systemd (`After=` with `Wants=`, or `Requires=` where it must not run without the other; a drop-in in `files/systemd/` or the unit template), and the restart handlers in `handlers/main.yml` follow the same order, because handlers run in the order of that file, not of the notifications. A service is never started early while it is half configured. (2) Its fail2ban jails are enabled right after the task file that configures it, with `security/fail2ban_jails.yml` (a jail is enabled only when its log exists, because fail2ban does not start without it; the service is started there only when it is completely configured), and they are also in the list at the end of `tasks/security/fail2ban.yml`. A new service gets its case in `tests/test_service_order.py` in the same commit. Before the owner is told that the code is ready for release, check both for every service of the role (the list is in [release](todo/release.md)).
