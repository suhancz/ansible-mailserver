# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 79, in progress 25, to do 85 (189 in total)
- Categories: done 1, in progress 9, not started 1
- 2026-12-08: the ci line was recounted from `todo/ci.md` (15 done, 12 in progress, 14 to do); the role line (3 in progress) was recounted from `todo/role.md`; the other category lines were not recounted.

## Goal

Kolab role complete and releasable as 3.0.0: tested backups and restore, no copies of shared rules in the instructions, green CI, owner items in the category files.

## Current state

The dated record of verified and closed work is in [closed work](todo/closed.md) (moved on 2026-11-30). Open facts stay here:

- Backups pass only with dummy services; the ten services that failed on the server built from `main` are not yet shown fixed on a server. In progress, not working. 2026-12-08: the backup timers are stopped while the services are offline (4274cb2, 183f649), after a reported LDAP test failure that a timer firing at midnight may explain; the LDAP test and the `backup_before_deploy` test with the timer checks are green on 1af6f7c, the MariaDB and vsftpd tests and the SSH twins are green on d8a12a6 (check runs, logs unread); 5e11b8b1 starts and stops the units with `systemd_service`, so these tests must pass again, see [ci](todo/ci.md).
- `main`: Dovecot and Horde backup fixes merged as #66 (2.6.3, 2f56b83). `ai-agent-config`: PRs #15 to #19, #22 and #23 merged; its `main` was green at b6edb96 (lint and tests read), the run of 91691cc is unread.
- PostfixAdmin (2026-11-30, ddde3dc): removal closed by the owner without server proof; the old address redirects to the Kolab web admin only on servers that had PostfixAdmin (owner rule, detection tested in CI on 3626324 and 297500e); the install task, templates, schema and Postfix SQL maps are deleted; CI and lint of ddde3dc unread; old PostfixAdmin databases, users and directories on existing servers are not cleaned; see [role](todo/role.md).
- Cyrus restore conditions (2026-12-01): the four-case test in `tests/restore_after_deploy.yml` and `tests/restore_cyrus_case.yml` passed in CI on f81676d (tests and lint); the item is closed in [backups](todo/backups.md). The test uses dummy services and sample files, so the mailbox restore items stay open. Results of 69d071f (Black fix) and 3aa4006 (the [Dovecot to Cyrus plan](todo/dovecot-to-cyrus.md)) are unread; see [recent CI](todo/recent-ci.md).
- CI timeout (2026-12-01): the `tests.yml` job limits (10, 20 and 5 min) are closed by the owner without a run that shows the cutoff; the manual smoke test was removed unrun (edee83b); see [ci](todo/ci.md).
- Kolab-native (2026-12-01): top priority of the owner; a first inventory of custom code with possible native equivalents is in [kolab-native](todo/kolab-native.md); it is partial and its native candidates are not checked on Kolab 16.
- Container (2026-12-02): the `Dockerfile`, `docker/`, `docker-compose.yml` and the [container docs](docs/container.md) exist (130eb3c). The job `container` in `tests.yml` tests them; it is not blocking (`continue-on-error: true`) and must be made blocking before the merge of PR #65; see [ci](todo/ci.md). 2026-12-08: the recursor package (5.5.0 alpha) reads `recursor.conf` as YAML; the role writes it as YAML since 2cd508c and 931877a (variables in `defaults/main.yml`, `copy` and `to_nice_yaml`, quick test `recursor-config`); afe592b adds the DNSDist split by source address with IPv6 and its test in the `recursor` mode. d8a12a6, read: the recursor starts; the ACME test and the container job fail at `lego` with `SERVFAIL` for the `_acme-challenge` names from DNSDist, and the failing hop is not known. 25f4ae9 makes the role wait for the DNS services (firewall, handlers, ports, PowerDNS API, DNSDist lookup, dnspython) before `lego`; 1cade415 and b5469755 make the three hops checks and put a failed check into the summary of the JSON log. Not yet read: the logs of these commits; the quick test `dns-ready` failed on 25f4ae9 with a cause that is not known. The lint job failed in Checkov (`CKV2_ANSIBLE_1`) on the PowerDNS API check of `wait_for_dns.yml`, a plain HTTP URL on the loopback; an inline `checkov:skip` comment on that task is the fix (owner), not yet shown green. Idempotent record changes (dd0a66e) are unverified in a real zone; the open findings are in [ci](todo/ci.md).
- HTTPS redirects (2026-12-08, owner): the redirects from HTTP to HTTPS are forced only after the role has confirmed that HTTPS works (certificate files, the certificate Apache serves for every name, an HTTPS answer, then the redirect itself); the state is kept in `/etc/httpd/https-confirmed`; loopback requests are never redirected. Written, not run: the quick test `https-gate` is static, and no CI run of the role has shown the check pass; see [role](todo/role.md).

## Categories

State in progress, done 0, in progress 1, to do 5 (top priority, owner, 2026-12-01):
[kolab-native: use Kolab-native features instead of custom code](todo/kolab-native.md)

State in progress, done 4, in progress 0, to do 17:
[tests: a CI test per change, area tests](todo/tests.md)

State in progress, done 15, in progress 12, to do 14 (recounted 2026-12-08):
[ci: CI first, test containers, timeouts](todo/ci.md)

State done, done 9, in progress 0, to do 0:
[recent CI and lint follow-ups](todo/recent-ci.md)

State in progress, done 23, in progress 0, to do 9:
[lint: Super-Linter, wording, pins, Trivy, modules, executables](todo/lint.md)

State in progress, done 7, in progress 8, to do 8:
[backups: Kolab backup and restore](todo/backups.md)

State in progress, done 3, in progress 1, to do 7:
[release: release 3.0 and the merge](todo/release.md)

State not started, done 0, in progress 0, to do 9:
[migration: Horde to Kolab in place, redirects](todo/migration.md)

State in progress, done 4, in progress 0, to do 12:
[addresses: address scheme and username leftovers](todo/addresses.md)

State in progress, done 13, in progress 0, to do 1:
[instructions: instruction cleanup and agent files](todo/instructions.md)

State in progress, done 1, in progress 3, to do 3 (recounted 2026-12-08):
[role: items from the start](todo/role.md)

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

## Open decisions

Each is an item in its category file; none is a new item.

- first release candidate `3.0.0-rc.1` and when to number the next ([release](todo/release.md))
- a `2.x` maintenance branch ([release](todo/release.md))
- display name of administrator aliases that do not look like names, for example `info@` ([addresses](todo/addresses.md))
- whether `.yamllint` should follow Prettier ([lint](todo/lint.md))
- when to drop the `/var/vmail` archive from the `postfix` backup ([backups](todo/backups.md))
- when to move from `ansible.mysql` to `ansible.mariadb` ([lint](todo/lint.md))
- information needed from the owner: whether the server has a volume or filesystem with snapshots ([backups](todo/backups.md)), and whether the Cyrillic and Greek name tables suit the family's names ([addresses](todo/addresses.md))
- how the `Dockerfile` can follow the rule to never pin `ansible-core` while the role runs on the Python 3.6 of AlmaLinux 8 ([ci](todo/ci.md))
- the PowerDNS repository gives alpha builds of the master branch (`pdns` 5.1.0 alpha1, recursor 5.5.0 alpha0); whether the role should stay on them ([ci](todo/ci.md))

## Findings of the task file review

2026-11-29, from reading the code only; nothing was run. Partial: 10 of the 56 files under `tasks/` were read (`main.yml`, `kolab/main.yml`, `kolab/add_kolab_user.yml`, `kolab/kolab_auth.yml`, `ldap/main.yml`, `ldap/convert_user_to_ldif.yml`, `backups/main.yml`, `mail/postfix.yml`, `mail/spamassassin.yml`, `mail/user_mail_alias.yml`), later also `ldap/add_admin_user_to_ldap_groups.yml` and `backups/restore_service_tarball_backup.yml`. Not read then (44 files): `dns` 15, `os` 3, `wireguard` 5, `misc` 6, `security` 5, `mail` 4 (`dkim.yml`, `dmarc.yml`, `imapsync.yml`, `postfixadmin.yml`, the last one deleted on 2026-11-30), `mariadb` 3, `httpd` 2 and `systemd` 1. These are findings, not counted items; move each to its category file when it is picked up. None of the files read mentions `TODO.md` or `todo/`. 2026-12-07: more of these files were read (parts of `dns`, `wireguard`, `security`, `httpd`, `mail` and `kolab`); their container findings are in the container items of [ci](todo/ci.md). 2026-12-08: `tasks/backups/backup_before_deploy.yml`, `restore.yml`, `backup_units.yml`, `vars/backup_services.yml`, the LDAP backup unit template, `tasks/dns/dns_records.yml`, `dyndns.yml`, `dnsdist.yml`, `pdns.yml`, `pdns_recursor.yml`, `local_dns_cache.yml`, `main.yml`, `configure_dyndns_subdomain.yml`, `propagate_dkim_txt_records.yml`, `propagate_ssl_txt_records.yml`, `poweradmin.yml`, `tasks/os/packages.yml`, `tasks/wireguard/main.yml`, `dns_records.yml`, `templates/dnsdist/dnsdist.conf.j2`, `tests/container_deploy.sh`, `docker/mailserver-converge.sh` and the service unit, `defaults/main.yml`, and the workflows `tests-acme.yml`, `tests-report.yml`, `tests-unit.yml`, `postfix-config.yml` and `tests.yml` were read; later the same day also `tasks/security/aide.yml`, `antivirus.yml`, `fail2ban.yml`, `firewall.yml`, `ssl.yml`, `tasks/os/main.yml`, `python.yml`, `tasks/misc/ftp.yml`, `tasks/mariadb/main.yml`, `create_mariadb_schema.yml`, `fill_mariadb_data.yml`, `tasks/wireguard/generate_wireguard_keys.yml`, `read_wireguard_config.yml`, `tasks/httpd/webdav.yml` and `tasks/dns/wait_for_dns.yml`. For the Ansible-native review 31 of the 56 task files are read, the other 25 are not.

Likely bugs:

- `kolab/main.yml`: the `labels.inc` pattern `username` matches any line with that word and `lineinfile` replaces only the last match (role, Roundcube login)
- fixed as drafts in cc4a4e4, unverified: the domain entry delete and recreate, and the `mydestination_3.cf` line that pointed at itself ([role](todo/role.md))
- `templates/systemd/ldap-backup.service.j2` has `Requires=dirsrv@<host>.service` and the backup timers use `OnCalendar=daily` with `Persistent=true`: a timer that fires while the instance is stopped starts it (handled for the deploy window by 4274cb2; the LDAP test is green on 1af6f7c)
- `tasks/dns/dns_records.yml`: the SOA task registered its result under the name of its loop variable (fixed in 5d4e6b2; the ACME test passed the task)
- the DNSDist rules treated all private ranges as internal, served the VPN names (zone `vpn.<domain>`) to any source, and left out the IPv6 ranges and addresses: the VPN client addresses were readable from outside (found 2026-12-08; fixed in afe592b; the views test has not passed yet, see [ci](todo/ci.md))
- `tasks/dns/propagate_dkim_txt_records.yml` and `propagate_ssl_txt_records.yml` use `community.general.dig`, a lookup plugin that runs on the controller: with `install.sh --host` it asks the DNS of the administrator machine, not the server; `propagate_ssl_txt_records.yml` is only named in commented-out code of `tasks/security/ssl.yml` (dead code, seen 2026-12-08)
- `tasks/security/fail2ban.yml` has two tasks with the same name, `Enable fail2ban jails`; the first one sets `ignoreip` (read 2026-12-08, not changed)
- `tasks/security/ssl.yml` writes the LEGO variables to `/root/.profile` (or `ansible_env.HOME`) with `lineinfile`, including the PowerDNS API key in clear text, mode `u=rw,go=` (read 2026-12-08; the same key is in `lego.env`)
- `tasks/httpd/webdav.yml` gives the group `apache` read access to `/etc/shadow` (`ug=r`, task `Allow Apache read /etc/shadow`), so the web server can read every password hash, for the PAM authentication of WebDAV (read 2026-12-08, not changed)
- `templates/httpd/kolab.conf.j2`, `kolab-le-ssl.conf.j2`, `webdav.conf.j2` and `webdav-le-ssl.conf.j2`: `ServerAlias` uses `custom_domains | join(' kolab.')`, which puts the prefix only between the items, so the first custom domain is an alias without the prefix (it can take over that domain from the main vhost) and `kolab.<first custom domain>` is missing (found 2026-12-08, not fixed)
- `templates/httpd/wildcard-le-ssl.conf.j2`: the catch-all HTTPS vhost redirects every unknown name to a video link (seen 2026-12-08, not changed)

Secrets and security:

- fixed (see [closed work](todo/closed.md)): the admin password in the `ldapadd` and `ldapmodify` arguments in `ldap/main.yml`, `ldap/convert_user_to_ldif.yml` and `ldap/add_admin_user_to_ldap_groups.yml`, and the debug print of the whole LDAP user entry in `kolab/add_kolab_user.yml`
- `kolab/main.yml`: `setup-kolab` gets both passwords as arguments; accepted by the owner, left as it is (see Decisions)
- `ldap/convert_user_to_ldif.yml`: `migrate_passwd.pl` gets the password as `LDAP_BINDCRED` in its environment (not yet an item)
- `ldap/main.yml`: `sssd.conf` binds as `cn=Directory Manager` with the admin password, and `ldap_tls_reqcert` is `allow`; the commented `dsconf` blocks show `-w` with the password and would bring the exposure back if enabled
- `backups/main.yml`: all of `/backup`, with the `ssl` archive (private keys) and the LDAP dumps, is BindFS-mounted into the WebDAV tree; the access control is not in the files read
- DNS ports: the authoritative server (5300) and the recursor (5301) may be reachable from outside and bypass DNSDist; the firewall rules were not inspected (see the DNS views item in [ci](todo/ci.md))
- `tasks/dns/pdns.yml`: the password and the API key of PowerDNS are written to `pdns.conf` with `lineinfile` (mode of the file not set by the task; not checked)

Leftovers and checks:

- `mail/spamassassin.yml` assumes Dovecot-era paths and tools (`/var/vmail`, `--username=vmail`, `/var/mail/SpamToJunk.sieve`, `sievec`); belongs to the Cyrus sieve item in [role](todo/role.md); the Razor registration commands run on every play
- dead code: the commented `dsconf` blocks in `ldap/main.yml` and a `TODO` in `kolab/add_kolab_user.yml`; the PostfixAdmin install task and the commented SQL block in `mail/postfix.yml` were removed on 2026-11-30 (see [role](todo/role.md)); the large commented ACME block in `tasks/security/ssl.yml` (read 2026-12-08)
- order: Kolab runs before `mail/postfix.yml`, so `postconf -e` may overwrite what Kolab set in `main.cf`; check on a server
- `kolab/add_kolab_user.yml` still writes `mail` and `alias` from `user.name` and `user.aliases`, not from the generated addresses (open item in [addresses](todo/addresses.md))
- WireGuard IPv6: the tasks derive the server address from the pool with `regex_replace(':0$', ':1')`, which does nothing for a pool that ends in `::`; the pool format is not known (seen 2026-12-08); the DNSDist template handles a pool that ends in `:` or `:0` only
- other YAML written from a text template: not searched; only `recursor.conf` is known (found 2026-12-08)
- the recursor serves `/etc/hosts` (`export_etc_hosts`), which holds the WireGuard names of `poweradmin.vpn.<domain>`, to every source that reaches it; DNSDist lets only the internal sources through (seen 2026-12-08 in the views test)
- `tasks/dns/poweradmin.yml` downloads PowerAdmin 3.4.2 on every run and renames the directory with `mv`; the DKIM and the ACME TXT tasks restart `pdns`, `pdns-recursor` and `dnsdist` on every run (read 2026-12-08, not run)
- `tasks/security/antivirus.yml` and `aide.yml` run `freshclam`, `sa-update -D` and `aide -u` on every run and report changed by exit code (read 2026-12-08, not changed)

## Working rules of the owner

- keep the non-Horde changes of `main`
- the test order and the local overrides are in `AGENTS.md`

## Resume prompt

In `suhancz/ansible-mailserver`, work on `feature/kolab` (draft PR #65). Read `suhancz/ai-agent-config` first, then `AGENTS.md` (its local overrides win), then this index, then only the category files the task touches, each whole. Read the CI logs of the head commit and close proven in-progress items; first the quick test `dns-ready` (it failed on 25f4ae9), then `test-pdns-recursor.json` (the summary lists a failed `dns-views` check; the three `SOA of the ACME name` lines name the failing hop), then the ACME test and the container job, then the backup tests (they run the changed `backup_before_deploy.yml`), then the SSH twins; check that the Checkov failure on `wait_for_dns.yml` is gone from the lint run (if the inline skip is ignored, move it to `.github/linters/.checkov.yaml`). Then check the HTTPS gate in the ACME or container log: the tasks of `tasks/httpd/force_https.yml` must pass, the redirect must answer 301, and a warning from the task that lists plain HTTP URLs of this server names the Kolab files that need HTTPS. The JSON logs show only the first 25 KB through the connector; the part after it is not readable. The container deployment (request 2) has a first version and a job that is not blocking yet: read its log, fix what it shows, and make it blocking before the merge; then backup and restore stages 2 and 3. For the Ansible-native review, read the 25 task files not yet read (see the findings), one at a time, and convert only what a module replaces safely. Do not call backups working until a backup and restore ran in CI.
