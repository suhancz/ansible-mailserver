# Agent instructions

This file is for every AI agent that works in this repository, whatever its
product or name.

## Order of reading

1. Read the canonical instructions in
   [suhancz/ai-agent-config](https://github.com/suhancz/ai-agent-config)
   first: its root
   [AGENTS.md](https://github.com/suhancz/ai-agent-config/blob/main/AGENTS.md),
   then the policy links that apply.
2. Then read this file. On a conflict, the rule under "Local overrides" wins.

What the shared instructions define is not repeated here. Do not add copies,
and remove any you find. Add a rule here only when it is specific to this
repository or is a local override with its reason.

## Local overrides

- Status files: `TODO.md` and `todo/` stay until the last commit before the
  pull request, then are deleted together; that commit also removes this
  bullet.
- Release: no push to `main`, no change of `VERSION` and no release until the
  full build of this branch passes. Reason: owner decision.

## Rules of this repository

- The CI logs are on the `ci-results` branch, in one folder per test category:
  `unit/`, `systemd/`, `container/`, `probes/` and `lint/` (the file has no
  `test-` prefix: `unit/unit.json`, `systemd/backups-functional.json`,
  `container/container.json`); `lint.json` stays at the top. A new test or
  probe log gets its folder in `tests/ci_log_layout.sh` (with a case in
  `tests/test_ci_log_layout.py`) and every report step runs that script before
  `tests/publish_ci_log.sh`, which adds the logs to the history of the branch.
  Never publish a log into the root of the branch. The header of every commit
  on the log branch ends with the branch that the run tested, in parentheses
  (`Full build results of 8254b09 (feature/release-2.8)`);
  `tests/publish_ci_log.sh` adds it from `CI_LOG_RUN_BRANCH`,
  `GITHUB_HEAD_REF` or `GITHUB_REF_NAME`, and a commit by hand does the same.
- This file is the only place of the instructions. Agents that do not read it
  by default are pointed to it: `CLAUDE.md` (imports it),
  `.gemini/settings.json` (Gemini CLI) and `.aider.conf.yml` (Aider);
  `tests/test_agent_instruction_files.py` checks them. Do not copy rules into
  those files. When another agent needs its own file, add a pointer to this
  one and a case in that test.
- Executable files (a shebang line, or a script that a workflow or a person
  starts directly) get the executable bit before the commit (`chmod +x`, or
  `git update-index --chmod=+x`) whenever the tools allow it. Say in the
  report when a file still needs it.
- Shared files: `tests/mask_log.sh` and `tests/publish_ci_log.sh` are copies of
  the `helpers/` files of `ai-agent-config`. The only difference is the tab
  indentation of `publish_ci_log.sh`, which `shfmt` needs here; keep it when
  you copy the file again.
- High priority: every change of what the server does needs a test in the same
  commit (a new or extended test in `tests/`, run by the `unit` job of
  `.github/workflows/tests.yml`, or a job of that workflow or of the full
  build). Before each commit name the functionality it changes and the test
  that covers it. If no test covers it, add one; if that is not possible yet,
  say so in the commit message, add the gap to `todo/ci.md` and tell the user.
- Never pin the version of a tool, an action, a collection or a package. Always
  use the latest, and use the canonical (current) names of modules and
  collections.
- Fixes are allowed on the branch they fix: what only `main` has goes to a
  separate branch and PR against `main`; what is in neither branch goes to the
  owner as instructions (a Bash one-liner for the server).
- Name files after what they do.
- Branch names (mrak MCP): `git_push` of the MCP server refuses a branch that
  it does not allow ("not an allowed push branch"). Name every task branch
  `feature/<task>`, also for CI or documentation work: `ci/<task>` was
  refused, `feature/<task>` was accepted. Do not push such a task with the
  GitHub connector instead; it writes whole files only.
- Read `README.md` for the role variables and keep it current when behaviour
  changes.
- MCP server (mrak): when a task needs something that the MCP tools cannot do
  (run a linter or formatter, search the code, read another branch, change a
  file in a small step), do not hand the owner a command to copy and paste.
  Suggest the extension of the MCP server that does it, with the patch, and
  use the new tool afterwards. Reason: the owner does not want to be a
  copy-and-paste proxy for the agent.
- Services (owner, 2026-12-16): the place of every service in the start order
  is declared in systemd (`After=` with `Wants=`, or `Requires=` where it must
  not run without the other; a drop-in in `files/systemd/` or the unit
  template), and the restart handlers in `handlers/main.yml` follow the same
  order, because handlers run in the order of that file, not of the
  notifications. A service is never started early while it is half
  configured. A new ordering gets its case in `tests/test_service_order.py` in
  the same commit. The rules of the FTP passive ports are the example: they
  need the cgroup of the running vsftpd, so their unit is `After=` and
  `PartOf=` `vsftpd.service` and their handler comes after `Restart vsftpd`.
