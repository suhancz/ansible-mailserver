# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 80, in progress 46, to do 159 (285 in total)
- 2026-12-18 (handover): `todo/upgrade-test.md` was recounted from the file: 10 items, 1 in progress (the baseline job, which ran once and failed at its first task, `getenforce` missing, see the file) and 9 to do (it was counted as 8 to do): in progress 45 to 46, to do 156 to 157. Two items were added in `todo/release.md`: the order (2.8.0 is released first on `feature/release-2.8`, then the released `main` is merged here and is the old version of the upgrade test) and the split of this file, which is over 30 KB: to do 157 to 159; the release line is 4, 0, 13. Categories: upgrade-test is in progress now (done 1, in progress 14, not started 4). No other mark changed; the reality check item was not advanced. The CI log of a run on this branch after `b7e555534` was not read.
- 2026-12-18: a new category file `todo/upgrade-test.md` was added with eight items, all to do (to do 149 to 157, total 273 to 281; the file count below is 19, not started 5). It is the plan for a fresh install test and a 2.x to 3.x upgrade test in CI, the record of what was read about the 2.x URLs, and the plan to Dockerize `main` through a 2.x patch release. Nothing was run.
- 2026-12-16 (later): three items were added and counted: in `todo/ci.md` the negative trust anchor of the container test (in progress, 43 to 44) and picking the best DNSSEC option from tests (to do, 147 to 148), and in `todo/release.md` confirming after the release whether a real server needs a negative trust anchor (to do, 148 to 149); the ci line is 10, 18, 12 and the release line 4, 0, 11.
- 2026-12-16: one item was added and counted in `todo/release.md` (check the start order and the fail2ban jails of every service before the release is declared ready): to do 146 to 147, and the release line below is 4, 0, 10. The reality check item (in progress, in `Current state`) got a second pass and its next steps changed; no other mark changed, and no log of a run on the new commit was read yet.
- 2026-12-15 (afternoon): one item was added and counted in `todo/migration.md` (migrate the email aliases of 2.x): to do 145 to 146. No other mark changed.
- 2026-12-15: the reality check item (in `Current state`, in progress) was added and counted: in progress 42 to 43. No other mark changed; the category files were not recounted.
- 2026-12-15: ten items were added and counted: five in `todo/backups.md` (to do 8 to 13) and five in `todo/migration.md` (to do 13 to 18); the totals above include them. No other mark changed.
- Categories: done 1, in progress 14, not started 4 (19 files in `todo/` with marks, listed by priority below)
- 2026-12-14: every mark of the 18 category files was counted again from the files, and the categories are ordered by importance and urgency. No mark changed: nothing was proven by CI or on a server since the last count. The totals grew from 189 because six category files had no line in this index (lint-full-codebase, network-admin, dns-security, fail2ban, task-review-handoff, kolab-gpg), and because `todo/role.md` (3 more items in progress), `todo/ci.md`, `todo/tests.md`, `todo/tls.md` and `todo/migration.md` had grown since their last count.
- 2026-12-08: the ci line was recounted from `todo/ci.md` (15 done, 12 in progress, 14 to do); the role line was recounted from `todo/role.md` (1 done, 5 in progress, 3 to do, with the VPN item; it said 3 in progress before, the file had 4); the other category lines and the totals above were not recounted.
- 2026-12-09: nothing was recounted for the commits of 2026-12-09 (see Current state); the new open points are findings or open decisions below, not counted items, and `todo/ci.md` and the other category files do not list these commits and jobs yet.
- 2026-12-13: the VPN item of `todo/role.md` is closed on CI proof, so that file now has 2 done, 4 in progress and 3 to do; the totals above were not recounted.
- 2026-12-13 (owner): one last item, to start only when every other item is done: check all of the code, remove what is unused and simplify it without changing what the owner asked for; see [release](todo/release.md). It is not in the counts above.

## Goal

Kolab role complete and releasable as 3.0.0: tested backups and restore, no copies of shared rules in the instructions, green CI, owner items in the category files.

## Current state

The dated record of verified and closed work is in [closed work](todo/closed.md) (moved on 2026-11-30). Open facts stay here:

- Backups pass only with dummy services; the ten services that failed on the server built from `main` are not yet shown fixed on a server. In progress, not working. 2026-12-08: the backup timers are stopped while the services are offline (4274cb2, 183f649); green on 1af6f7c and d8a12a6 (check runs, logs unread); 5e11b8b1 changed the tasks, so the tests must pass again, see [ci](todo/ci.md).
- `main`: Dovecot and Horde backup fixes merged as #66 (2.6.3, 2f56b83). `ai-agent-config`: PRs #15 to #19, #22 and #23 merged; its `main` was green at b6edb96 (lint and tests read), the run of 91691cc is unread.
- PostfixAdmin (2026-11-30, ddde3dc): removal closed by the owner without server proof; the old address redirects to the Kolab web admin only on servers that had PostfixAdmin (owner rule, detection tested in CI on 3626324 and 297500e); the install task, templates, schema and Postfix SQL maps are deleted; CI and lint of ddde3dc unread; old PostfixAdmin databases, users and directories on existing servers are not cleaned; see [role](todo/role.md).
- Cyrus restore conditions (2026-12-01): the four-case test in `tests/restore_after_deploy.yml` and `tests/restore_cyrus_case.yml` passed in CI on f81676d (tests and lint); the item is closed in [backups](todo/backups.md). The test uses dummy services and sample files, so the mailbox restore items stay open. Results of 69d071f (Black fix) and 3aa4006 (the [Dovecot to Cyrus plan](todo/dovecot-to-cyrus.md)) are unread; see [recent CI](todo/recent-ci.md).
- CI timeout (2026-12-01): the `tests.yml` job limits (10, 20 and 5 min) are closed by the owner without a run that shows the cutoff; the manual smoke test was removed unrun (edee83b); see [ci](todo/ci.md).
- Kolab-native (2026-12-01): top priority of the owner; a first inventory of custom code with possible native equivalents is in [kolab-native](todo/kolab-native.md); it is partial and its native candidates are not checked on Kolab 16.
- Container (2026-12-02): the `Dockerfile`, `docker/`, `docker-compose.yml` and the [container docs](docs/container.md) exist; the job `container` in `tests.yml` tests them, is not blocking and must be made blocking before the merge of PR #65. 2026-12-08: the recursor reads `recursor.conf` as YAML and the role writes it so; the DNSDist split by source address and its test exist; the role waits for the DNS services before `lego`. The ACME test and the container job fail at the DNS lookup before `lego` with `SERVFAIL` from DNSDist; the cause is not known (hypothesis: the default health check of DNSDist; 38c6cb99 changes it). 2026-12-16: the run 49679562096 on `cba5da4f4` passed the ACME test and failed the container job with the same `SERVFAIL`, so the failure comes and goes; the hop status in the container log shows pdns answering and the recursor and DNSDist failing the same way with extended error 12 (NSEC Missing), the recursor's queries to the root and TLD servers failing (a DNSSEC proof for `test` is likely missing; details in [ci](todo/ci.md)); the restart order pdns, recursor, DNSDist, the waits and the systemd drop-ins are in the commit that carries this line, not run. The `php-kolabformat` cause is read from the ACME log of 039e6cbb (both Kolab packages need PHP 7.2); 7062ca0b rebuilds `php-kolabformat` and `php-kolab` for the enabled PHP, not run. See [ci](todo/ci.md).
- Tests of 2026-12-08: the quick tests `dns-ready`, `https-gate` and `task-review` did not parse (plain YAML list entries with a colon and a space); fixed in 5e374496 and 38c6cb99, not yet shown green. The lint job failed in Checkov (`CKV2_ANSIBLE_1`) on the PowerDNS API check of `wait_for_dns.yml` before the inline skip of 19dfb3ea; not yet shown green.
- HTTPS redirects (2026-12-08, owner): the redirects from HTTP to HTTPS are forced only after the role has confirmed that HTTPS works (certificate files, the certificate Apache serves for every name, an HTTPS answer, then the redirect itself); the state is kept in `/etc/httpd/https-confirmed`; loopback requests are never redirected. The names of the VPN clients are not gated (not known whether they serve HTTPS); the owner wants them proxied instead of redirected, not done, see [role](todo/role.md). Written, not run: the quick test `https-gate` is static, and no CI run of the role has shown the check pass.
- Client certificates (2026-12-08): the selection of the certificates to request again, its test and the DynDNS name fix are pushed (d82fdb69, c75631f9, e149665e). Not run: no CI or server result read. See [ci](todo/ci.md) and [role](todo/role.md).
- VPN (2026-12-08, owner): the clients should reach the server and each other, use the server as DNS, and reach the internet and their own local network. Closed 2026-12-13 on CI proof (run 49147650565 on 80039a9fa: `vpn-routing` 0 checks failed in 33 stages, `wireguard-addresses` failed=0). Pushed: forwarding from `wg0` to `wg0`, client routes in `wireguard_client_routes` (the internet without the private ranges), CIDR masks in the configs, the server address calculation, `no_log` on the key tasks (03ac1e7e, 997c7b39, 48718622). The test shows two clients reaching each other in network namespaces with iptables; how firewalld treats `wg0`, and a DNS answer through the server, are not shown. See [role](todo/role.md).
- CI of 2026-12-13 (run 49147650565 on 80039a9fa, read from `ci-results`; the run as a whole is red): `unit`, `vpn-routing`, `wireguard-addresses` and `systemd/backups-functional` (no failed task) are green. The jobs `acme`, `container` and `pdns-recursor` stop at `Install the DNF packages of DNS`: dnf cannot check the signature of `dnsdist-2.2.0-0.alpha0.master`, because the PowerDNS master repositories are signed with 0xFD380FBB while the role listed 0xCBC8B383 and imported no key. Changed in `tasks/os/packages.yml` (the key of the six master repository entries, and an `rpm_key` task), not pushed or run yet; the SERVFAIL at the DNS lookup is not seen in this run, because the jobs stop before it. The `sssd` log holds only `No such container: testhost`, so the result of that job is unknown. The lint run of 80039a9fa checked the changed files only and passed in all eleven linters; the logs of the earlier lint runs were replaced, so the pylint, PHP and textlint fixes are not yet shown green.
- Status of 2026-12-15, branch `feature/kolab`, last code commit `fe401c6a8` (CI unread):
  - [ ] in progress: SSSD second-run check. Red on `4335b5003`: the log names the test task `Create the request of the test certificate` (`openssl_csr_pipe`, keeps no file, so it always reports a change) in `tests/dyndns_integration.yml`; all other checks passed. Fixed with `changed_when: false`, not run. The playbooks of both SSSD scripts now run with `-v`, and `recap_unchanged` of both names the changed tasks. A new check shows that `root` is refused by `httpd-sssd` with its Linux password, so the unused default `httpd_pam_deny_users` was removed. Done when the `sssd` log of the next CI run on this change shows both second runs unchanged and the root check OK.
  - [ ] Backup-only, restore-only and upgrade-only runs by tag: see [backups](todo/backups.md).
  - [ ] In-place 2.x to 3.x upgrade: see [migration](todo/migration.md); open decisions are listed there.
  - [ ] in progress: reality check of 2026-12-15 (owner: read the readme, the todo files and the code; delete an unused file or variable only when its exact functionality is confirmed elsewhere, otherwise record that functionality or a review-needed note here; update the documents; do not infer behavior). State at `9bba3400b`, pushed. Second pass of 2026-12-16, only for what the service-order work touched: `AGENTS.md`, `memory/MEMORY.md`, `todo/release.md`, `tasks/security/fail2ban.yml`, `tasks/dns/main.yml`, `handlers/main.yml` and the `ci-results` folders `probes/` and `unit/` were read and checked against the code; nothing was found unused and nothing was deleted; the rest of the codebase was not read. Read and checked against the code, no mismatch: `todo/fail2ban.md`, `todo/dns-security.md`, `todo/backups.md`, `todo/tls.md`, `todo/migration.md`, `todo/dovecot-to-cyrus.md`, `todo/kolab-gpg.md`, `todo/release.md`, `todo/lint-full-codebase.md`, and the VPN and WireGuard parts of `todo/network-admin.md` and `todo/tests.md`. Corrected: the removed `convert_user_to_ldif.yml` in `TODO.md` and `todo/addresses.md` (5e8eb7995), the VPN status in `todo/network-admin.md` (b1bc873c9), two task files missing from `todo/task_files.md` (now 96 files, 54 not named; 1f0cfb1cb), the peer test now covered by `vpn-routing` in `todo/tests.md` (9bba3400b). Not read yet, or read without a check against the code: `todo/ci.md`, `todo/role.md`, `todo/closed.md`, `todo/recent-ci.md`, `todo/lint.md`, `todo/instructions.md` (read, not checked), `todo/instructions-agents-md.md`, `todo/kolab-native.md`, `todo/task-review-handoff.md`, `README.md`, `RELEASING.md`, `docs/`. Still unexplained from the readme and defaults comparison: `authorized_submit_users`, `dkim_selector`, `helo_access`, `postgrey_whitelist_clients`, `rbl_override`, `spamassassin_rules`, `dyndns_client_ref`, `userhost_ldap_password`. No search for unused files was run beyond `tasks/`, `files/ldap/` and `tests/` names. Kept on purpose, owner decision open: `files/ldap/allowpwchange.ldif` (nothing refers to it; the ACIs of `user_password_access.ldif.j2` and `ssh_key_access.ldif.j2` cover only `userPassword` and `sshPublicKey`, see [tls](todo/tls.md)) and `tasks/os/users.yml` (not imported, its `user_info` is read nowhere, but that it is replaced in full by the LDAP tasks is not shown; `tasks/ldap/wheel.yml` not read). Done when every file above is read and checked, the readme is compared with the code and the eight variables are settled.
  - Next steps in order: 1. read the logs of the service-order commit on `ci-results` (lint, `unit/unit.json` (runs `tests/test_service_order.py`), `unit/main-order.json`, the ACME and container logs with the status of every DNS hop, the systemd logs) and fix what is red; 2. read the `sssd` log of the latest commit and fix the named task; 3. finish the rule "Services" for every service listed in [release](todo/release.md): jails of Cyrus IMAP, Sieve, MongoDB, Roundcube and PAM right after their task files, and the systemd dependencies of Postfix, Apache, Cyrus IMAP, kolabd and manticore; 4. continue the reality check (the list above); 5. replace the `always` tags of `backup_before_deploy.yml` and `restore.yml`; 6. start the upgrade tasks.
  - Resume prompt: on `feature/kolab` read `AGENTS.md` (rule "Services"), `memory/MEMORY.md`, this file and `todo/release.md`; read the CI logs of the newest commit on `ci-results` and fix what is red, starting with the DNS `SERVFAIL` of the container job (the recursor fails the DNSSEC proof for `example.test`, see [ci](todo/ci.md); the negative trust anchor is set only in the container test (`tests/extra_vars.yml`), read whether the container job passes the lookup with it, then test the other options and pick the best, see [ci](todo/ci.md)); then enable the missing per-service jails and add the missing systemd dependencies, each with a case in `tests/test_service_order.py`; then continue the reality check from the in-progress item above (delete nothing without confirming the same functionality elsewhere) and `todo/backups.md`.
- Task file review of 2026-12-09 (owner: use Ansible modules, fix what the reading shows, commit, push, continue). Everything below is pushed and none of it was run; no CI result was read, and nothing shows a login through SSSD, PAM or the MariaDB plugin (the tests are static: they read the files).
  - 4817d6ab and 97dd79f1: the static `task-fixes` tests (`tests/task_fixes.yml`, job in `.github/workflows/tests-unit.yml`) and the rewritten IMAP tests.
  - 37145cb6 and e8dfe11b: the IMAP sync runs from systemd units and timers, not from cron; a missing `imapsync` is fatal; the first sync of a remote server starts after the converge without blocking the play; a failure notifies (`OnFailure`) and the sync is retried on the next role run; the daily timer exists for the users with `sync`. Unit behavior, `OnFailure` and the marker are not tested at runtime.
  - 89e7f590 and e53c603a: Postfix idempotence fixes and the `postfix-tasks` job.
  - e4ec9864: Apache hardening: the BindFS mounts of the certificates are read-only and carry the SELinux context `httpd_sys_content_t` (`httpd_use_fusefs` stays off), and `/etc/shadow` is back to `root:root 0000`.
  - bf2ff424: WebDAV and the VPN site log in through `mod_authnz_pam` with the service `httpd-sssd` (`pam_sss` only, no `pam_unix`): SSSD answers from its cache when LDAP is down, only for users who logged in on this server before; local-only accounts cannot log in to these two sites; PowerAdmin still binds to LDAP directly. It also fixes the static check of `httpd_use_fusefs` from e4ec9864.
  - 4b705fbc: the firewall tells ports from services by their form and does not restart firewalld; `freshclam` runs only without a database; MariaDB safe mode runs without a shell, the reset file with the root password is private and removed, the SQL files moved from `/tmp` to the root-only `/opt/mailserver/sql`; a third play in `tests/native_modules.yml`.
  - 41ba4e2f: users log in to MariaDB with the LDAP password (`auth_pam`, `pam_sss`, `mariadb_ldap_users`, default the admin user with all privileges, `[]` turns it off); the readme names the SELinux risk.
  - 5aab3298: the fourth play of `tests/native_modules.yml` for that login.
  - SELinux for the MariaDB PAM plugin (`mysqld_t`) is not tested on a server: GitHub issue #72 has the steps for after the bare metal deployment (check, per-domain permissive, `audit2allow`, install the module, then put it in the role).
- User sites `<label>.<domain>` (2026-12-10 and 2026-12-11): the first version is pushed (589051344, 68fcd2548, 8d270e215, d368bbd5b, e77d4ed76), and so is the push design of 2026-12-11 (065ea8b78); nothing was run on a host. Package tasks (owner, 2026-12-11): the `package` module is used wherever a task needs only a name and a state; `dnf` stays where it needs `enablerepo`, `list`, `skip_broken`, `allow_downgrade` or `disable_gpg_check` (PHP 7.4 and 8.3, UEK, the optional Kolab packages, the rebuilt Kolab packages, the list of offered builds). The task of `tasks/httpd/webdav.yml` that installed `mod_authnz_pam` a second time was removed with its test assertion; the module comes from `files/dnf/webdav.txt`. Owner decision: compute only when something changes, no timer. The Apache helper follows the users in LDAP with the content synchronization search (python-ldap, read-only account over LDAPS) and builds its label index in memory only for a change; a request never waits for LDAP, and without python-ldap or the plugins it falls back to `ldapsearch` for an unknown label. The role installs `python3-ldap` from `files/dnf/userhosts.txt` and enables the Retro Changelog and Content Synchronization plugins (restart of the directory server). `tests/test_userhost_map.py` has 23 unit tests; the whole suite passed (115 tests). Open: the synchronization was never run against a directory server, the ACL script helps only interactive logins, and the ACI, the first login with the skeleton and the Apache and SELinux access were not seen on a host. The category counts were not recounted. See [role](todo/role.md).

## Categories

All counts below were made again on 2026-12-14. Order: importance first, then urgency (what blocks the merge or keeps CI red comes before what waits for a server).

Priority 1, top of the owner and the blocker of the merge:

State in progress, done 0, in progress 1, to do 5 (top priority, owner, 2026-12-01):
[kolab-native: use Kolab-native features instead of custom code](todo/kolab-native.md)

State in progress, done 0, in progress 1, to do 10 (high priority, owner, 2026-12-16; blocks the `container` job, written not run):
[selinux: permissive for Kolab and the measures that SELinux no longer covers](todo/selinux.md)

State in progress, done 10, in progress 18, to do 12 (CI is red on the head, so this is the most urgent):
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

State in progress, done 23, in progress 0, to do 9:
[lint: Super-Linter, wording, pins, Trivy, modules, executables](todo/lint.md)

State in progress, done 0, in progress 1, to do 6:
[lint of the full codebase: Codespell, Black, isort, Pylint, ShellCheck, SQLFluff, ansible-lint](todo/lint-full-codebase.md)

State not started, done 0, in progress 0, to do 9:
[task review handoff: files of the task review that are left](todo/task-review-handoff.md)

Priority 4, long-term items (finish before the merge, owner):

State in progress, done 4, in progress 0, to do 13:
[addresses: address scheme and username leftovers](todo/addresses.md)

State not started, done 0, in progress 0, to do 18:
[migration: in-place 2.x to 3.x upgrade, Horde to Kolab, redirects](todo/migration.md)

State in progress, done 0, in progress 1, to do 9 (temporary, deleted before the merge; the old version is the released 2.8):
[upgrade-test: fresh install and 2.x to 3.x tests in CI, Dockerizing main (temporary)](todo/upgrade-test.md)

State not started, done 0, in progress 0, to do 7:
[network-admin: DynDNS names, PowerAdmin, WireGuard GUI and LDAP source](todo/network-admin.md)

State not started, done 0, in progress 0, to do 1:
[kolab-gpg: GPG support in the Kolab webmail](todo/kolab-gpg.md)

Priority 5, merge and housekeeping (last):

State in progress, done 4, in progress 0, to do 13:
[release: release 3.0 and the merge](todo/release.md)

State in progress, done 13, in progress 0, to do 1:
[instructions: instruction cleanup and agent files](todo/instructions.md)

State done, done 9, in progress 0, to do 0:
[recent CI and lint follow-ups](todo/recent-ci.md)

## Decisions of the owner

- Cyrus mail data backup: take a snapshot and back that up, no downtime ([backups](todo/backups.md))
- tools: `latest` everywhere, adjust the linters when needed, also in `ai-agent-config` ([lint](todo/lint.md))
- long-term items (migration plan, address scheme): finish first; no merge into `main` and no release until every item is solved; release candidates are the exception ([release](todo/release.md))
- marks stay in this index, not in `AGENTS.md` ([instructions](todo/instructions.md))
- 2026-11-28: read `ai-agent-config` first, local overrides in `AGENTS.md` win, no copies of shared rules here ([instructions](todo/instructions.md))
- 2026-11-29: the lint items listed in [closed work](todo/closed.md) are closed without CI proof ([lint](todo/lint.md))
- 2026-11-29: take only the shared logging helpers, the link check and their tests from `ai-agent-config`; keep the tab copy of the publishing helper ([lint](todo/lint.md))
- 2026-11-29: remove PostfixAdmin from `feature/kolab` without changing `main`. Redirect the old Apache admin URL to Kolab admin and apply the admin-page IP restrictions from `main` to both URLs. Verify access from allowed and disallowed clients. Fetchmail was configured on `main`; live use and Kolab parity remain unverified ([role](todo/role.md)).
- 2026-11-29: work through the todo list, items in progress first, always the lowest hanging fruit; no new tasks of the agent's own unless explicitly necessary
- 2026-11-29: the `setup-kolab` password arguments stay as they are; not raised again on this branch; a linter exception says no better way was found now and the current way works (decision in `memory/MEMORY.md`)
- 2026-11-30: the `AGENTS.md` item in the instructions category is closed without proof for the files not yet read for plain-text mentions of `TODO.md` and `todo/` ([instructions](todo/instructions.md), detail in [the detail file](todo/instructions-agents-md.md))
- 2026-11-30: the redirect configs of the old PostfixAdmin address keep the old filenames, `templates/httpd/postfixadmin.conf.j2` and `postfixadmin-le-ssl.conf.j2` ([role](todo/role.md))
- 2026-11-30: backups come first, in this order: confirm backup and restore on the current `main` for everything through Ansible, with test cases in the preferred OS containers, released from `main` as 2.7.0; merge the relevant parts into `feature/kolab` and check them here; then Horde and Dovecot backups must be compatible with the Kolab and Cyrus restore or be convertible, also checked here ([backups](todo/backups.md))
- 2026-12-15: usable backups come first; the migration is a one-time use of them. Backup-only, restore-only and upgrade-only runs are selected by tags, per operation and per component, and unrelated tag runs neither back up, stop nor restore anything ([backups](todo/backups.md))
- 2026-12-18: CI tests both a fresh Kolab install and an upgrade (a machine built with the role of `main`, then the role of `feature/kolab` applied to it); the upgrade test and its tools are deleted before the merge; any change to `main` that this needs (for example for Docker) is made as a release of `main`: 2.8.0, prepared first on `feature/release-2.8` (owner, 2026-12-18), and the old version of the upgrade test is that release; packages are installed from the requirements files, not from lists copied into the Ansible tasks and the Dockerfile ([upgrade-test](todo/upgrade-test.md))
- 2026-12-15: upgrade a 2.x machine (2.7.2) to 3.x in place on the same host and migrate everything (mail, calendars, tasks, contacts, notes); the cleanup of the legacy Maildirs follows only after a verification of the IMAP content and the functionality, and the final archive is kept 30 days by default, configurable ([migration](todo/migration.md))
- 2026-11-30: redirects and links to old services exist only on a server where the old service existed before, not on new deployments; this holds for every migration in the repository, with a detection fact and a test on a clean host and an old host ([migration](todo/migration.md), first case in [role](todo/role.md))
- 2026-11-30: `tasks/mariadb/fill_mariadb_data.yml` stays in the role even without a caller after the PostfixAdmin removal, because it may be useful for the backup restore ([backups](todo/backups.md), [role](todo/role.md))
- 2026-11-30: everything PostfixAdmin is removed except the conditional redirect, including the `postfix-mysql` package, and the removal item is closed without server proof ([role](todo/role.md))
- 2026-12-01: the `tests.yml` job timeout item is closed without a run that shows the cutoff ([ci](todo/ci.md))
- 2026-12-01: top priority: wherever the role has custom code and Kolab has a native equivalent, use the native one instead ([kolab-native](todo/kolab-native.md))
- 2026-12-02: the container deployment test job is not blocking until the end; making it blocking is a condition for the merge of PR #65 ([ci](todo/ci.md))
- 2026-12-08: the role targets the latest version of every tool, no PowerDNS 4.x support, and writes the config format of the latest tools ([ci](todo/ci.md))
- 2026-12-08: DNS changes must be idempotent and must not delete existing records; updates are allowed ([ci](todo/ci.md))
- 2026-12-08: the PowerDNS recursor test is split off into its own workflow, and its log is masked and saved on the `ci-results` branch ([ci](todo/ci.md))
- 2026-12-08: internal DNS clients are LAN addresses, the server itself and the VPN; they get recursion and the VPN names; every other source gets the public names only, VPN names refused. Pure PowerDNS cannot split by source on one address, so DNSDist and the recursor stay ([ci](todo/ci.md))
- 2026-12-08: YAML files are produced with `copy` and `to_nice_yaml` (with the `---` document start in the content), not from a Jinja text template; their settings are variables in `defaults/main.yml`, with an `_extra` variable that is merged over them ([ci](todo/ci.md))
- 2026-12-08: before `lego` runs, all DNS services must be up and configured (firewall open before the handlers are flushed); the checks use Ansible modules, `dnspython` is installed and used, `bind-utils` stays installed ([ci](todo/ci.md))
- 2026-12-08: Ansible-native modules instead of commands wherever a module exists; tests are as atomic as possible; every test logs masked JSON ([ci](todo/ci.md))
- 2026-12-08: ansible-lint (`command-instead-of-module`) is the check for the commands that it knows; `tests/native_modules.yml` covers only what lint does not know, no separate check for `systemctl`; the stale text logs of `ci-results` are deleted once by hand, no automation ([ci](todo/ci.md))
- 2026-12-08: a linter exception is made inline on the task where the linter supports it, not for the whole repository; the Checkov `CKV2_ANSIBLE_1` skip of the PowerDNS API check is inline in `tasks/dns/wait_for_dns.yml` ([ci](todo/ci.md))
- 2026-12-08: HTTP is redirected to HTTPS only when the certificates exist and HTTPS is confirmed to work, and the role tests that itself; an exception for plain HTTP is added only where an externally facing API needs it (none found so far); local tooling uses HTTPS where the redirect is set ([role](todo/role.md))
- 2026-12-08: the names of the VPN clients are not gated on HTTPS, because it is not known whether the clients serve it; they should be proxied, not redirected (scheme, port and reach open) ([role](todo/role.md))
- 2026-12-08: when the cause of a failure is not known, the role or the test prints what is needed to find it (diagnosis in a rescue), instead of a guess alone ([ci](todo/ci.md))
- 2026-12-08: all VPN clients reach the server and each other, use the server as DNS, and reach the internet and the other addresses of their own local network ([role](todo/role.md))
- 2026-12-09: Apache gets no access to `/etc/shadow`; the web logins of WebDAV and the VPN site go through PAM with `pam_sss` only, so that SSSD gives the Linux fallback (credential cache) when LDAP is down; PowerAdmin stays on direct LDAP ([role](todo/role.md))
- 2026-12-09: users log in to MariaDB with their LDAP password through PAM and SSSD; the SELinux risk is written in the readme and GitHub issue #72 describes the fix after the bare metal deployment ([role](todo/role.md))
- 2026-12-13: templates that the linters cannot parse as they are get their Jinja tags in comments (`#{% ... +%}`) and are linted again after rendering (`tests/rendered_lint.yml`, `tests/lint_rendered.sh`, quick test `rendered-lint`); no file-wide or repository-wide exception. The only inline exception is the `SC1083` disable at the hostname placeholder of `templates/dyndns/dynamic_dns_client.sh.j2`. The password of that client is passed as base64. The units of the IMAP sync and de-duplication get their passwords as files, not as an environment file: `/etc/imapsync/<user>/old.pass` and `new.pass` (mode 0400, owned by the user of the units; imapsync reads them with `--passfile1` and `--passfile2`, imapdedup through `IMAPDEDUP_PASSWORD`). The quotes of an environment file made `dotenv-linter` report `QuoteCharacter`; without quotes every special character needs a backslash, which systemd 239 reads back unchanged (`tests/envfile_unquoted.sh`); systemd 239 has no `LoadCredential=` (found once in a container; that one-time probe was removed on 2026-12-14, because a test for a one-time investigation is not kept). The test `tests/envfile_unquoted.sh` and the workflow `envfile-unquoted.yml` stay, because they test a behavior the role relies on. So there is no `dotenv-linter` and no exception for it ([ci](todo/ci.md))

## Open decisions

Each is an item in its category file, except the last three, which are from 2026-12-09 and not in a category file yet; none is a new task.

- first release candidate `3.0.0-rc.1` and when to number the next ([release](todo/release.md))
- a `2.x` maintenance branch ([release](todo/release.md))
- display name of administrator aliases that do not look like names, for example `info@` ([addresses](todo/addresses.md))
- whether `.yamllint` should follow Prettier ([lint](todo/lint.md)); 2026-12-16: a root `.yamllint` now extends `.github/linters/.yaml-lint.yml` (not shown that the CI linter reads it)
- when to drop the `/var/vmail` archive from the `postfix` backup ([backups](todo/backups.md))
- 2.x to 3.x upgrade: the deployed 2.x version, the account and alias mapping and whether the password hashes can be reused; the local mail import method and the Horde export path; how Kolab holds notes, wiki pages, shares and filters; the rollback storage, the cutover window and the retention of the database dumps ([migration](todo/migration.md))
- when to move from `ansible.mysql` to `ansible.mariadb` ([lint](todo/lint.md))
- information needed from the owner: whether the server has a volume or filesystem with snapshots ([backups](todo/backups.md)), and whether the Cyrillic and Greek name tables suit the family's names ([addresses](todo/addresses.md))
- how the `Dockerfile` can follow the rule to never pin `ansible-core` while the role runs on the Python 3.6 of AlmaLinux 8 ([ci](todo/ci.md))
- the PowerDNS repository gives alpha builds of the master branch (`pdns` 5.1.0 alpha1, recursor 5.5.0 alpha0); whether the role should stay on them ([ci](todo/ci.md))
- the proxy of the VPN client names: scheme and port of the backend, and whether the internet or only the VPN and the LAN may reach them ([role](todo/role.md))
- the privileges of the MariaDB accounts of the LDAP users: the admin user gets all privileges by default (`*.*:ALL`), so its LDAP password is a database admin password
- whether the Python packages of `tasks/os/python.yml` are pinned: the two files for the Ansible modules and `--upgrade` in the virtual environments take whatever version is newest at the run
- whether PowerAdmin binds to LDAP with a read-only user instead of `cn=Directory Manager` (its vhost holds that password)

## Findings of the task file review

2026-11-29, from reading the code only; nothing was run. Partial: 37 of the 56 files under `tasks/` were read for the Ansible-native review (details in [ci](todo/ci.md)). These are findings, not counted items; move each to its category file when it is picked up. None of the files read mentions `TODO.md` or `todo/`.

Likely bugs:

- `kolab/main.yml`: the `labels.inc` pattern `username` matches any line with that word and `lineinfile` replaces only the last match (role, Roundcube login)
- fixed as drafts in cc4a4e4, unverified: the domain entry delete and recreate, and the `mydestination_3.cf` line that pointed at itself ([role](todo/role.md))
- `templates/systemd/ldap-backup.service.j2` has `Requires=dirsrv@<host>.service` and the backup timers use `OnCalendar=daily` with `Persistent=true`: a timer that fires while the instance is stopped starts it (handled for the deploy window by 4274cb2; the LDAP test is green on 1af6f7c)
- `tasks/dns/dns_records.yml`: the SOA task registered its result under the name of its loop variable (fixed in 5d4e6b2; the ACME test passed the task)
- the DNSDist rules treated all private ranges as internal, served the VPN names (zone `vpn.<domain>`) to any source, and left out the IPv6 ranges and addresses: the VPN client addresses were readable from outside (found 2026-12-08; fixed in afe592b; the views test has not passed yet, see [ci](todo/ci.md))
- `tasks/dns/propagate_dkim_txt_records.yml` and `propagate_ssl_txt_records.yml` use `community.general.dig`, a lookup plugin that runs on the controller: with `install.sh --host` it asks the DNS of the administrator machine, not the server; `propagate_ssl_txt_records.yml` is only named in commented-out code of `tasks/security/ssl.yml` (dead code, seen 2026-12-08)
- `tasks/security/ssl.yml` writes the LEGO variables to `/root/.profile` (or `ansible_env.HOME`) with `lineinfile`, including the PowerDNS API key in clear text, mode `u=rw,go=` (read 2026-12-08; the same key is in `lego.env`)
- fixed in e4ec9864 and bf2ff424, not run: `tasks/httpd/webdav.yml` gave the group `apache` read access to `/etc/shadow` (`ug=r`) for the PAM authentication of WebDAV; the file is `root:root 0000` again and WebDAV and the VPN site use SSSD (see Current state)
- `templates/httpd/wildcard-le-ssl.conf.j2`: the catch-all HTTPS vhost redirects every unknown name, the VPN client names included, to a video link (seen 2026-12-08, not changed)
- `tasks/mail/imapsync.yml`: the IMAP sync moved from cron to systemd units and timers in e8dfe11b (not run); how the IMAP passwords are stored now, and the command line of the dedup job, were not read again for this index (2026-12-08 reading: passwords in the cron environment and `~/.cron_secrets`, the dedup job passed the password on the command line)
- `tasks/mail/postfix.yml`: `newaliases`, `postconf -e` and `postmap` report changed on every run (no module exists; `postmap` of the whitelists runs only on a change since 1bc3ae03); `/var/vmail` is changed recursively on every run (read 2026-12-08); idempotence fixes in 89e7f590, not run
- fixed in 1bc3ae03, not run: the `ServerAlias` of the Kolab and WebDAV templates (prefix dropped for the first custom domain, empty line without custom domains), the two LDAP directives of the WebDAV HTTPS vhost on one line, the WebDAV HTTPS config (LDAP admin password) readable by every local user, two tasks named `Enable fail2ban jails`, the Postfix HELO and RBL whitelist regular expressions (a double-quoted `\b` is a backspace, so the lines were added on every run), the Razor steps and the SpamAssassin timer restart on every run, the executable mode of the MongoDB limits file
- fixed in 03ac1e7e and 997c7b39, not run: the WireGuard private and pre-shared keys were not hidden from the output of a failed task or `-v` (`no_log` now); the Kolab web admin access list named a client of another user with the admin user (the owner now); the server cidr with `replace('.0','.1')` (see [role](todo/role.md))
- fixed in 4b705fbc, not run: `tasks/security/firewall.yml` tried every value as a port, let firewalld fail, and caught that in a `rescue` to try a service, and restarted firewalld on every change; `tasks/mariadb/main.yml` crashed in the reset path when `reset` or `forgotten_mariadb_root_password` was not set, started safe mode with a shell and an ampersand without waiting for the socket, and wrote the file with the new root password to `/tmp` with mode `u=rw,og=r`, with a backup copy, and left it there; the schema and data SQL files of `tasks/mariadb/` were in `/tmp` with predictable names, readable by every local user
- `tasks/mariadb/main.yml`: the task `Secure the MySQL root user for UNIX socket connections` sets `plugin_auth_string: unix_socket` without `plugin`; `plugin: unix_socket` would replace the password of `root@localhost`, which the task above sets again on every run; left as it was, marked with a todo (read 2026-12-09, see issue #72)
- `tasks/mariadb/` SQL files: nothing in the old layout of the default branch reads the moved `/tmp/ansible-mailserver-install.<database>_schema.sql` or `_data.sql` outside these two files; not checked on this branch

Secrets and security:

- fixed (see [closed work](todo/closed.md)): the admin password in the `ldapadd` and `ldapmodify` arguments in `ldap/main.yml`, `ldap/convert_user_to_ldif.yml` and `ldap/add_admin_user_to_ldap_groups.yml`, and the debug print of the whole LDAP user entry in `kolab/add_kolab_user.yml`
- `kolab/main.yml`: `setup-kolab` gets both passwords as arguments; accepted by the owner, left as it is (see Decisions)
- `ldap/main.yml`: `sssd.conf` binds as `cn=Directory Manager` with the admin password, and `ldap_tls_reqcert` is `allow`; the commented `dsconf` blocks show `-w` with the password and would bring the exposure back if enabled
- `backups/main.yml`: all of `/backup`, with the `ssl` archive (private keys) and the LDAP dumps, is BindFS-mounted into the WebDAV tree; the access control is not in the files read
- DNS ports: the authoritative server (5300) and the recursor (5301) may be reachable from outside and bypass DNSDist; the firewall rules were not inspected (2026-12-16: `tasks/dns/pdns.yml` sets `local-address` to `0.0.0.0 [::]` and the recursor listens on `0.0.0.0:5301` and `[::]:5301`, so only the firewall keeps them private) (see the DNS views item in [ci](todo/ci.md))
- `tasks/dns/pdns.yml`: the password and the API key of PowerDNS are written to `pdns.conf` with `lineinfile` (mode of the file not set by the task; not checked)
- the PowerAdmin vhost (`templates/httpd/poweradmin-le-ssl.conf.j2`) still holds the `cn=Directory Manager` password for its LDAP login (2026-12-09; the WebDAV vhost no longer does)
- MariaDB LDAP login: an LDAP password gives the admin user all database privileges by default; with SELinux enforcing the login may be denied until a policy module is added (issue #72); the package that provides `auth_pam.so` is not known for the MariaDB of the server, the role stops with a message when the file is missing

Leftovers and checks:

- `mail/spamassassin.yml` assumes Dovecot-era paths and tools (`/var/vmail`, `--username=vmail`, `/var/mail/SpamToJunk.sieve`, `sievec`); belongs to the Cyrus sieve item in [role](todo/role.md)
- review needed (2026-12-15): deleted `files/postfix/master.cf` (the old Plesk and PostfixAdmin file; only a commented task used it). Its functions: `submission` on 587 with encrypted TLS, Dovecot SASL (`private/auth`) and `content_filter=amavisfeed:[127.0.0.1]:10024`; the `amavisfeed` LMTP client and a re-injection listener on `127.0.0.1:10025`; `pre-cleanup` with the three MySQL virtual alias maps (PostfixAdmin, removed); `smtps` on 465 (now added by `tasks/mail/postfix.yml`). Replaced in the code (read 2026-12-15): `content_filter` is `smtp-amavis:[127.0.0.1]:10024`, the Kolab value (the comment in `tasks/mail/postfix.yml` says the `amavisfeed` transport of the old file does not exist with Kolab). Not shown from the code: that Kolab's own `master.cf` has the same `submission` options and the re-injection listener on `127.0.0.1:10025`; compare with `tests/probes/kolab_fresh_install.sh` output or a Kolab host
- review needed (2026-12-15): `templates/dovecot/report-spam.sieve.j2` is not used by any task, test or document. It was a Dovecot sieve script (`vnd.dovecot.report`) that reports a message to `spam-report@<domain>` when a user files it in the Spam folder. Nothing replaces it: only the alias `spam-report` exists (`tasks/kolab/main.yml`). Decide with the Cyrus sieve item in [role](todo/role.md) whether Cyrus reports or learns from messages that users file as spam; delete the file after that
- dead code: the commented `dsconf` blocks in `ldap/main.yml` and a `TODO` in `kolab/add_kolab_user.yml`; the PostfixAdmin install task and the commented SQL block in `mail/postfix.yml` were removed on 2026-11-30 (see [role](todo/role.md)); the large commented ACME block in `tasks/security/ssl.yml` (read 2026-12-08)
- order: Kolab runs before `mail/postfix.yml`, so `postconf -e` may overwrite what Kolab set in `main.cf`; check on a server
- `kolab/add_kolab_user.yml` still writes `mail` and `alias` from `user.name` and `user.aliases`, not from the generated addresses (open item in [addresses](todo/addresses.md))
- WireGuard IPv6: the tasks derive the server address from the pool with `regex_replace(':0$',':1')`, which does nothing for a pool that ends in `::`; the pool format is not known (seen 2026-12-08); the DNSDist template handles a pool that ends in `:` or `:0` only
- other YAML written from a text template: not searched; only `recursor.conf` is known (found 2026-12-08)
- the recursor serves `/etc/hosts` (`export_etc_hosts`), which holds the WireGuard names of `poweradmin.vpn.<domain>`, to every source that reaches it; DNSDist lets only the internal sources through (seen 2026-12-08 in the views test)
- `tasks/dns/poweradmin.yml` downloads PowerAdmin 3.4.2 on every run and renames the directory with `mv`; the DKIM and the ACME TXT tasks restart `pdns`, `pdns-recursor` and `dnsdist` on every run (read 2026-12-08, not run)
- `tasks/security/antivirus.yml`: `freshclam` runs only without a database since 4b705fbc (not run); `sa-update -D` still runs on every run and reports changed by exit code 0; `aide.yml` runs `aide -u` on every run and reports changed by exit code (read 2026-12-08)
- `tasks/os/python.yml` installs the packages of the Ansible modules into the system Python with `pip` and the virtual environments with `--upgrade`; the requirement files were not read for pins (read 2026-12-09, not changed)
- `tasks/security/firewall.yml`: a number without protocol (`51820`) is now taken as the name of a service and fails with the message of firewalld; the callers of the task were not checked for such a value
- read 2026-12-08 for the Ansible-native review (not counted in the 37 above, the count was not updated): `tasks/systemd/autorestart.yml`, `failure_notification.yml`, `tasks/wireguard/main.yml` and `generate_wireguard_keys.yml`; not yet read in `tasks/wireguard/`: `define_vpn_clients.yml` (read for the pool check), `detect_legacy_postfixadmin.yml`, `dns_records.yml`, `gather_wireguard_config_sections.yml`, `read_wireguard_config.yml`
- read 2026-12-09 (not counted either): `tasks/security/fail2ban.yml` (modules only, no change), `firewall.yml`, `antivirus.yml`, `tasks/os/python.yml`, `tasks/mariadb/main.yml`, `create_mariadb_schema.yml` and `fill_mariadb_data.yml`, `tasks/httpd/main.yml` and `webdav.yml`; not read yet: `tasks/os/users.yml` and the other files of `tasks/os/`

## Working rules of the owner

- keep the non-Horde changes of `main`
- the test order and the local overrides are in `AGENTS.md`

## Resume prompt

In `suhancz/ansible-mailserver`, work on `feature/kolab` (draft PR #65). Read `suhancz/ai-agent-config` first, then `AGENTS.md` (its local overrides win), then this index, then only the category files the task touches, each whole. Read the CI logs of the head commit and close proven in-progress items; first the quick tests `dns-ready`, `https-gate` and `task-review` (their YAML was fixed), then `test-pdns-recursor.json` (the summary lists a failed `dns-views` check), then the ACME test and the container job: the task `Find the nameservers of the ACME names` of `tasks/dns/wait_for_dns.yml` prints the status of every hop when it fails, and `tasks/kolab/php_kolabformat.yml` rebuilds `php-kolabformat` and `php-kolab` (7062ca0b; read what the warning or the PHP check says); then the backup tests, then the SSH twins; check that the Checkov failure on `wait_for_dns.yml` and the Prettier finding on `tests/dns_ready.yml` are gone from the lint run (if the inline skip is ignored, move it to `.github/linters/.checkov.yaml`). Then check the HTTPS gate in the ACME or container log: the tasks of `tasks/httpd/force_https.yml` must pass, the redirect must answer 301, and a warning from the task that lists plain HTTP URLs of this server names the Kolab files that need HTTPS. A JSON log is longer than some tools show at once: read it from the end, for example `git show origin/ci-results:sssd/sssd.json | tail -c 12000` after `git fetch`; the failure and the recap are near the end of the `sections` list. A tool that reads in parts (the `offset` of the MCP tool `git_show`) does the same. The container deployment (request 2) has a first version and a job that is not blocking yet: read its log, fix what it shows, and make it blocking before the merge; then backup and restore stages 2 and 3. Read the results of the static tests pushed on 2026-12-09 (`task-fixes`, `postfix-tasks`, and the four plays of `tests/native_modules.yml`; none was read) and list them in `todo/ci.md`, which does not have them yet. For the Ansible-native review, read the task files not yet read (see the findings; the count of 19 was not updated; the rest of `tasks/os/` and `tasks/wireguard/` are left), one at a time, convert only what a module replaces safely and fix the mistakes that the reading shows. After the bare metal deployment, follow issue #72 for the SELinux policy of the MariaDB PAM login. A CI test for the VPN (two container peers ping each other through the server) is still to do. Do not call backups working until a backup and restore ran in CI.
