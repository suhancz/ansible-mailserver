# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md`, the files `TODO-*.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 80, in progress 57, to do 149 (286 in total)
- Categories: done 1, in progress 14, not started 4 (19 files in `todo/` with marks, listed by priority below)
- 2026-12-18 (split): this index was 50 KB and is split by topic into [count history, goal and current state](TODO-history-and-state.md) and [owner decisions, open decisions, findings and the old resume prompt](TODO-decisions-and-findings.md). The text was moved without changes. The two files are next to the index and not in `todo/`, so that their relative links keep working. The split item of [release](todo/release.md) is in progress (the link check was not run): in progress 46 to 47, to do 159 to 158; the release line is 4, 1, 12. No other mark changed.
- The dated history of the counts, with the 2026-12-18 handover line, is in the first file above.

done 1, in progress 3, to do 0

- [DNS over HTTPS](todo/doh.md)

## Goal

Kolab role complete and releasable as 3.0.0: tested backups and restore, no copies of shared rules in the instructions, green CI, owner items in the category files.

## Order of work and state

- Order (owner, 2026-12-18): release 2.8.0 first on `feature/release-2.8` (state in the `TODO.md` of that branch), then merge the released `main` into this branch; the upgrade test uses the released 2.8 as the old version ([upgrade-test](todo/upgrade-test.md), [release](todo/release.md)).
- Current state, with the facts and next steps of 2026-12-15 and 2026-12-16: [count history, goal and current state](TODO-history-and-state.md).
- Owner decisions, the open decisions (14), the findings of the task file review and the working rules: [decisions and findings](TODO-decisions-and-findings.md).

## Resume prompt

In `suhancz/ansible-mailserver`, work on `feature/kolab` (draft PR #65). Read `suhancz/ai-agent-config` first, then `AGENTS.md` (its local overrides win), then this index, then only the category files the task touches, each whole. `main` 2.10.1 (2026-12-31) is merged here (the changelog lists 2.10.0 and 2.10.1; 2.9.6 came in with `3a29391feb` on 2026-12-29). The state of 2027-01-02, with the next steps and the resume prompt, is in [upgrade-test](todo/upgrade-test.md); its reality check was partial and the counts below were not recounted. Check whether a newer release exists and merge it. Reality check of 2026-12-29 (partial; the full pass is still the in-progress item in [count history, goal and current state](TODO-history-and-state.md)): the eight variables that were unexplained (`authorized_submit_users`, `dkim_selector`, `helo_access`, `postgrey_whitelist_clients`, `rbl_override`, `spamassassin_rules`, `dyndns_client_ref`, `userhost_ldap_password`) are each set in `defaults/main.yml`, named in `README.md` and used by at least one task, so none is unused and nothing was deleted. `files/ldap/allowpwchange.ldif` still has no reference (owner decision open, see [tls](todo/tls.md)); `tasks/os/users.yml` is still not imported (the import is commented out in `tasks/main.yml`; owner decision open). The CI logs of `3a29391feb` were not read. Read the CI logs of the head commit on `ci-results` and close proven in-progress items; fix what is red. The older resume prompt, with the list of tests to read in order, is at the end of [decisions and findings](TODO-decisions-and-findings.md); the next steps of 2026-12-15 are in the current state file. A JSON log is longer than some tools show at once: read it from the end or in parts. Do not call backups working until a backup and restore ran in CI.

## Categories

All counts below were made again on 2026-12-14. Order: importance first, then urgency (what blocks the merge or keeps CI red comes before what waits for a server).

Priority 1, top of the owner and the blocker of the merge:

State in progress, done 0, in progress 1, to do 5 (top priority, owner, 2026-12-01):
[kolab-native: use Kolab-native features instead of custom code](todo/kolab-native.md)

State in progress, done 0, in progress 1, to do 10 (high priority, owner, 2026-12-16; blocks the `container` job, written not run):
[selinux: permissive for Kolab and the measures that SELinux no longer covers](todo/selinux.md)

State in progress, done 10, in progress 18, to do 13 (CI is red on the head, so this is the most urgent; the image layer cache is urgency high, owner, 2026-12-18):
[ci: CI first, test containers, timeouts](todo/ci.md)

State in progress, done 4, in progress 0, to do 19:
[tests: a CI test per change, area tests](todo/tests.md)

State in progress, done 7, in progress 8, to do 13 (owner, 2026-11-30: backups come first; 2026-12-15: usable backups and tag runs before the migration):
[backups: Kolab backup and restore](todo/backups.md)

Priority 2, features that are written but not shown to work:

State in progress, done 2, in progress 7, to do 3:
[role: items from the start](todo/role.md)

State in progress, done 0, in progress 7, to do 3:
[fail2ban: jails, logins through PAM and SSSD, DynDNS login](todo/fail2ban.md)

State in progress, done 0, in progress 1, to do 13:
[tls: TLS only and LDAPS](todo/tls.md)

State in progress, done 4, in progress 0, to do 5:
[dns-security: DNS and security task review](todo/dns-security.md)

Priority 3, lint and review work that keeps CI green:

State in progress, done 23, in progress 6, to do 3:
[lint: Super-Linter, wording, pins, Trivy, modules, executables](todo/lint.md)

State in progress, done 0, in progress 5, to do 2:
[lint of the full codebase: Codespell, Black, isort, Pylint, ShellCheck, SQLFluff, ansible-lint](todo/lint-full-codebase.md)

State not started, done 0, in progress 0, to do 9:
[task review handoff: files of the task review that are left](todo/task-review-handoff.md)

Priority 4, long-term items (finish before the merge, owner):

State in progress, done 4, in progress 0, to do 13:
[addresses: address scheme and username leftovers](todo/addresses.md)

State not started, done 0, in progress 0, to do 18:
[migration: in-place 2.x to 3.x upgrade, Horde to Kolab, redirects](todo/migration.md)

State in progress, done 0, in progress 1, to do 9 (the tests stay after the release, owner, 2026-12-21; the old version is the head of the 2.x line):
[upgrade-test: fresh install, 2.x to 3.x and 3.x to 3.x tests in CI, Dockerizing main](todo/upgrade-test.md)

State not started, done 0, in progress 0, to do 7:
[network-admin: DynDNS names, PowerAdmin, WireGuard GUI and LDAP source](todo/network-admin.md)

State not started, done 0, in progress 0, to do 1:
[kolab-gpg: GPG support in the Kolab webmail](todo/kolab-gpg.md)

Priority 5, merge and housekeeping (last):

State in progress, done 4, in progress 1, to do 12:
[release: release 3.0 and the merge](todo/release.md)

State in progress, done 13, in progress 0, to do 1:
[instructions: instruction cleanup and agent files](todo/instructions.md)

State done, done 9, in progress 0, to do 0:
[recent CI and lint follow-ups](todo/recent-ci.md)
