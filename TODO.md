# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 64, in progress 15, to do 72 (151 in total)
- Categories: done 0, in progress 9, not started 1

## Goal

Kolab role complete and releasable as 3.0.0: tested backups and restore, no copies of shared rules in the instructions, green CI, owner items in the category files.

## Current state

- CI reporting change: `a069164` updated `linter.yml` so `lint.log` starts with a checked-files section.
- CI of a069164 (2026-11-29, pull request run): all 12 checks green, five test jobs, DevSkim, the executable check and the lint job. `lint.log` names a069164, no failed linters, and its checked-files section shows `meta/main.yml` (yamllint, Prettier) and both WireGuard `.sh.j2` templates (shfmt, shellcheck, bash-exec) with exit 0. This closes the `BASH` and `SHELL_SHFMT` errors of the 18f8388 run. CI of beadd8b: `case_dup_name` and `case_dup_address` stopped at the intended checks, the other cases passed. CI of f817394 (Markdown only): all 16 checks green, `test-unit.log` shows `test_repository_links_resolve` passing.
- Log branch move (2026-11-29, closed): `lint.log` and the test logs are on `ci-results`, added through `tests/publish_ci_log.sh`, which keeps the history. CI of d0fde04: all 12 checks green, `lint.log` success with no failed linter, `test-unit.log` success with 14 tests. Two follow-ups are open in [lint](todo/lint.md).
- Sync with `ai-agent-config` (2026-11-29, 018c823): the memory-file rule and the permanent-instruction rule left `AGENTS.md` as copies of shared rules; the linter versions are in `memory/MEMORY.md`. CI of cc29891 (head after 018c823): all 12 checks green, `test-unit.log` success with 14 tests; the lint log text was not read. See [instructions](todo/instructions.md).
- Draft fixes for the first two role items (2026-11-29, cc4a4e4, with 89d9b40): the domain entry task and the `mydestination_3.cf` tasks of `tasks/kolab/main.yml`; unverified on a server, no test runs them, causes unproven. CI of 89d9b40 and of 34a5ce6 (the status commit after it): all checks green (the whole-role syntax check parses the new `ldap_attrs` task); the log text was not read. See [role](todo/role.md) and the gap in [tests](todo/tests.md).
- Kolab LDAP aliases: `f41faf6` fixed alias construction and removed full-entry debug output, adding `no_log` to the lookup. `155f2b3` added the regression playbook, `0c63315` wired it into CI, and `463ac01` changed it to run the production alias-building task. The published `test-kolab-aliases.log` for `463ac01` confirms all three cases passed: two aliases, an empty list, and no aliases key. Other job logs were not reviewed; live LDAP writes and delivery remain unverified.
- LDAP admin password (2026-11-29, `f5c04f4`, `d3e4c40`): `ldapadd` and `ldapmodify` in `tasks/ldap/` now run through `tasks/ldap/run_ldap_tool.yml` with `-y /dev/stdin`, so the password is no longer in their arguments. The published `test-ldap-password.log` of `d3e4c40` shows success: fake tools received the password on stdin only, no `-w`, a tolerated error passes, any other error fails. Not run against a real LDAP server; the lint log was not read. A first run of the test failed because of `environment` on `include_tasks` (fault of the test, fixed in `d3e4c40`).
- Verified: `.github/executable-files.txt` is absent from the `.github/` directory at `00e2987`.
- Closed by owner decision on 2026-11-29 without CI proof, in [lint](todo/lint.md): the `lint.log` excerpt layout, the `check_links.py` tests, the `meta/main.yml` follow-ups, the yamllint warnings, and the rest of the shebang-rule item. Each item names what was not verified. The category files other than lint were not reconciled.
- Backups pass only with dummy services; the ten services that failed on the server built from `main` are not yet shown fixed on a server. In progress, not working.
- `main`: Dovecot and Horde backup fixes merged as #66 (2.6.3, 2f56b83). `ai-agent-config`: PRs #15 to #19, #22 and #23 merged; its `main` was green at b6edb96 (lint and tests read), the run of 91691cc is unread.

## Categories

State in progress, done 4, in progress 0, to do 17:
[tests: a CI test per change, area tests](todo/tests.md)

State in progress, done 7, in progress 1, to do 4:
[ci: CI first, test containers, timeouts](todo/ci.md)

State in progress, done 6, in progress 0, to do 3:
[recent CI and lint follow-ups](todo/recent-ci.md)

State in progress, done 23, in progress 0, to do 9:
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

State in progress, done 0, in progress 2, to do 4:
[role: items from the start](todo/role.md)

## Decisions of the owner

- Cyrus mail data backup: take a snapshot and back that up, no downtime ([backups](todo/backups.md))
- tools: `latest` everywhere, adjust the linters when needed, also in `ai-agent-config` ([lint](todo/lint.md))
- long-term items (migration plan, address scheme): finish first; no merge into `main` and no release until every item is solved; release candidates are the exception ([release](todo/release.md))
- marks stay in this index, not in `AGENTS.md` ([instructions](todo/instructions.md))
- 2026-11-28: read `ai-agent-config` first, local overrides in `AGENTS.md` win, no copies of shared rules here ([instructions](todo/instructions.md))
- 2026-11-29: the lint items listed under Current state are closed without CI proof ([lint](todo/lint.md))
- 2026-11-29: take only the shared logging helpers, the link check and their tests from `ai-agent-config`; keep the tab copy of the publishing helper ([lint](todo/lint.md))
- 2026-11-29: remove PostfixAdmin from `feature/kolab` without changing `main` (pending, `025bf25`). Redirect the old Apache admin URL to Kolab admin and apply the admin-page IP restrictions from `main` to both URLs. Verify access from allowed and disallowed clients. Fetchmail was configured on `main`; live use and Kolab parity remain unverified ([role](todo/role.md)).
- 2026-11-29: work through the todo list, items in progress first, always the lowest hanging fruit; no new tasks of the agent's own unless explicitly necessary
- 2026-11-29: the `setup-kolab` password arguments stay as they are; not raised again on this branch; a linter exception says no better way was found now and the current way works (decision in `memory/MEMORY.md`)

## Open decisions

Each is an item in its category file; none is a new item.

- first release candidate `3.0.0-rc.1` and when to number the next ([release](todo/release.md))
- a `2.x` maintenance branch ([release](todo/release.md))
- display name of administrator aliases that do not look like names, for example `info@` ([addresses](todo/addresses.md))
- whether `.yamllint` should follow Prettier ([lint](todo/lint.md))
- when to drop the `/var/vmail` archive from the `postfix` backup ([backups](todo/backups.md))
- when to move from `ansible.mysql` to `ansible.mariadb` ([lint](todo/lint.md))
- information needed from the owner: whether the server has a volume or filesystem with snapshots ([backups](todo/backups.md)), and whether the Cyrillic and Greek name tables suit the family's names ([addresses](todo/addresses.md))

## Findings of the task file review

2026-11-29, from reading the code only; nothing was run. Partial: 10 of the 56 files under `tasks/` were read (`main.yml`, `kolab/main.yml`, `kolab/add_kolab_user.yml`, `kolab/kolab_auth.yml`, `ldap/main.yml`, `ldap/convert_user_to_ldif.yml`, `backups/main.yml`, `mail/postfix.yml`, `mail/spamassassin.yml`, `mail/user_mail_alias.yml`), later also `ldap/add_admin_user_to_ldap_groups.yml` and `backups/restore_service_tarball_backup.yml`. Not read (44 files): `dns` 15, `os` 3, `wireguard` 5, `misc` 6, `security` 5, `mail` 4 (`dkim.yml`, `dmarc.yml`, `imapsync.yml`, `postfixadmin.yml`), `mariadb` 3, `httpd` 2 and `systemd` 1. These are findings, not counted items; move each to its category file when it is picked up. None of the files read mentions `TODO.md` or `todo/`.

Likely bugs:

- `kolab/main.yml`: the `labels.inc` pattern `username` matches any line with that word and `lineinfile` replaces only the last match (role, Roundcube login)
- fixed as drafts in cc4a4e4, unverified: the domain entry delete and recreate, and the `mydestination_3.cf` line that pointed at itself ([role](todo/role.md))

Secrets and security:

- fixed (see Current state): the admin password in the `ldapadd` and `ldapmodify` arguments in `ldap/main.yml`, `ldap/convert_user_to_ldif.yml` and `ldap/add_admin_user_to_ldap_groups.yml`, and the debug print of the whole LDAP user entry in `kolab/add_kolab_user.yml`
- `kolab/main.yml`: `setup-kolab` gets both passwords as arguments; accepted by the owner, left as it is (see Decisions)
- `ldap/convert_user_to_ldif.yml`: `migrate_passwd.pl` gets the password as `LDAP_BINDCRED` in its environment (not yet an item)
- `ldap/main.yml`: `sssd.conf` binds as `cn=Directory Manager` with the admin password, and `ldap_tls_reqcert` is `allow`; the commented `dsconf` blocks show `-w` with the password and would bring the exposure back if enabled
- `backups/main.yml`: all of `/backup`, with the `ssl` archive (private keys) and the LDAP dumps, is BindFS-mounted into the WebDAV tree; the access control is not in the files read

Leftovers and checks:

- `mail/spamassassin.yml` assumes Dovecot-era paths and tools (`/var/vmail`, `--username=vmail`, `/var/mail/SpamToJunk.sieve`, `sievec`); belongs to the Cyrus sieve item in [role](todo/role.md); the Razor registration commands run on every play
- dead code: `mail/postfixadmin.yml` is commented out of `main.yml` (removal tracked in [role](todo/role.md)), the commented SQL block in `mail/postfix.yml`, the commented `dsconf` blocks in `ldap/main.yml`, a `TODO` in `kolab/add_kolab_user.yml`
- order: Kolab runs before `mail/postfix.yml`, so `postconf -e` may overwrite what Kolab set in `main.cf`; check on a server
- `kolab/add_kolab_user.yml` still writes `mail` and `alias` from `user.name` and `user.aliases`, not from the generated addresses (open item in [addresses](todo/addresses.md))

## Working rules of the owner

- keep the non-Horde changes of `main`
- the test order and the local overrides are in `AGENTS.md`

## Resume prompt

In `suhancz/ansible-mailserver`, work on `feature/kolab` (draft PR #65). Read `suhancz/ai-agent-config` first, then `AGENTS.md` (its local overrides win), then this index, then only the category files the task touches, each whole. Read the CI logs of the head commit and close proven in-progress items. Build the full deployment in a container (request 2) only when all else is done, then backup and restore stages 2 and 3. Do not call backups working until a backup and restore ran in CI.
