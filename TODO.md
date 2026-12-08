# Work status (index)

Work on `feature/kolab` (draft PR #65). `TODO.md` and the `todo/` directory are deleted together in the last commit before the merge (owner). Before that, finish every open box or move it where the owner says.

Marks (owner, 2026-11-27): `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified (not proven by CI or on a server, or only for an older version). An item closes only on CI or server proof.

## Summary

- Items: done 79, in progress 25, to do 85 (189 in total)
- Categories: done 1, in progress 9, not started 1
- 2026-12-08: the ci line was recounted from `todo/ci.md` (15 done, 12 in progress, 14 to do); the role line was recounted from `todo/role.md` (1 done, 5 in progress, 3 to do, with the VPN item; it said 3 in progress before, the file had 4); the other category lines and the totals above were not recounted.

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
- Container (2026-12-02): the `Dockerfile`, `docker/`, `docker-compose.yml` and the [container docs](docs/container.md) exist; the job `container` in `tests.yml` tests them, is not blocking and must be made blocking before the merge of PR #65. 2026-12-08: the recursor reads `recursor.conf` as YAML and the role writes it so; the DNSDist split by source address and its test exist; the role waits for the DNS services before `lego`. The ACME test and the container job fail at the DNS lookup before `lego` with `SERVFAIL` from DNSDist; the cause is not known (hypothesis: the default health check of DNSDist; 38c6cb99 changes it; the next run prints the status of every hop). The `php-kolabformat` cause is read from the ACME log of 039e6cbb (both Kolab packages need PHP 7.2); 7062ca0b rebuilds `php-kolabformat` and `php-kolab` for the enabled PHP, not run. See [ci](todo/ci.md).
- Tests of 2026-12-08: the quick tests `dns-ready`, `https-gate` and `task-review` did not parse (plain YAML list entries with a colon and a space); fixed in 5e374496 and 38c6cb99, not yet shown green. The lint job failed in Checkov (`CKV2_ANSIBLE_1`) on the PowerDNS API check of `wait_for_dns.yml` before the inline skip of 19dfb3ea; not yet shown green.
- HTTPS redirects (2026-12-08, owner): the redirects from HTTP to HTTPS are forced only after the role has confirmed that HTTPS works (certificate files, the certificate Apache serves for every name, an HTTPS answer, then the redirect itself); the state is kept in `/etc/httpd/https-confirmed`; loopback requests are never redirected. The names of the VPN clients are not gated (not known whether they serve HTTPS); the owner wants them proxied instead of redirected, not done, see [role](todo/role.md). Written, not run: the quick test `https-gate` is static, and no CI run of the role has shown the check pass.
- Client certificates (2026-12-08): the selection of the certificates to request again, its test and the DynDNS name fix are pushed (d82fdb69, c75631f9, e149665e). Not run: no CI or server result read. See [ci](todo/ci.md) and [role](todo/role.md).
- VPN (2026-12-08, owner): the clients should reach the server and each other, use the server as DNS, and reach the Internet and their own local network. Pushed, not run: forwarding from `wg0` to `wg0`, client routes in `wireguard_client_routes` (the Internet without the private ranges), CIDR masks in the configs, the server address calculation, `no_log` on the key tasks (03ac1e7e, 997c7b39, 48718622). No test shows two clients reaching each other; how firewalld treats `wg0` is not known. See [role](todo/role.md).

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

State in progress, done 1, in progress 5, to do 3 (recounted 2026-12-08):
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
- 2026-12-08: the names of the VPN clients are not gated on HTTPS, because it is not known whether the clients serve it; they should be proxied, not redirected (scheme, port and reach open) ([role](todo/role.md))
- 2026-12-08: when the cause of a failure is not known, the role or the test prints what is needed to find it (diagnosis in a rescue), instead of a guess alone ([ci](todo/ci.md))
- 2026-12-08: all VPN clients reach the server and each other, use the server as DNS, and reach the Internet and the other addresses of their own local network ([role](todo/role.md))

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
- the proxy of the VPN client names: scheme and port of the backend, and whether the internet or only the VPN and the LAN may reach them ([role](todo/role.md))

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
- `tasks/httpd/webdav.yml` gives the group `apache` read access to `/etc/shadow` (`ug=r`, task `Allow Apache read /etc/shadow`), so the web server can read every password hash, for the PAM authentication of WebDAV (read 2026-12-08, not changed)
- `templates/httpd/wildcard-le-ssl.conf.j2`: the catch-all HTTPS vhost redirects every unknown name, the VPN client names included, to a video link (seen 2026-12-08, not changed)
- `tasks/mail/imapsync.yml` keeps the IMAP passwords in the cron environment of the user and in `~/.cron_secrets`, and the dedup job passes the password on the command line (read 2026-12-08, not changed)
- `tasks/mail/postfix.yml`: `newaliases`, `postconf -e` and `postmap` report changed on every run (no module exists; `postmap` of the whitelists runs only on a change since 1bc3ae03); `/var/vmail` is changed recursively on every run (read 2026-12-08, not changed)
- fixed in 1bc3ae03, not run: the `ServerAlias` of the Kolab and WebDAV templates (prefix dropped for the first custom domain, empty line without custom domains), the two LDAP directives of the WebDAV HTTPS vhost on one line, the WebDAV HTTPS config (LDAP admin password) readable by every local user, two tasks named `Enable fail2ban jails`, the Postfix HELO and RBL whitelist regular expressions (a double-quoted `\b` is a backspace, so the lines were added on every run), the Razor steps and the SpamAssassin timer restart on every run, the executable mode of the MongoDB limits file
- fixed in 03ac1e7e and 997c7b39, not run: the WireGuard private and pre-shared keys were not hidden from the output of a failed task or `-v` (`no_log` now); the Kolab web admin access list named a client of another user with the admin user (the owner now); the server cidr with `replace('.0','.1')` (see [role](todo/role.md))

Secrets and security:

- fixed (see [closed work](todo/closed.md)): the admin password in the `ldapadd` and `ldapmodify` arguments in `ldap/main.yml`, `ldap/convert_user_to_ldif.yml` and `ldap/add_admin_user_to_ldap_groups.yml`, and the debug print of the whole LDAP user entry in `kolab/add_kolab_user.yml`
- `kolab/main.yml`: `setup-kolab` gets both passwords as arguments; accepted by the owner, left as it is (see Decisions)
- `ldap/convert_user_to_ldif.yml`: `migrate_passwd.pl` gets the password as `LDAP_BINDCRED` in its environment (not yet an item)
- `ldap/main.yml`: `sssd.conf` binds as `cn=Directory Manager` with the admin password, and `ldap_tls_reqcert` is `allow`; the commented `dsconf` blocks show `-w` with the password and would bring the exposure back if enabled
- `backups/main.yml`: all of `/backup`, with the `ssl` archive (private keys) and the LDAP dumps, is BindFS-mounted into the WebDAV tree; the access control is not in the files read
- DNS ports: the authoritative server (5300) and the recursor (5301) may be reachable from outside and bypass DNSDist; the firewall rules were not inspected (see the DNS views item in [ci](todo/ci.md))
- `tasks/dns/pdns.yml`: the password and the API key of PowerDNS are written to `pdns.conf` with `lineinfile` (mode of the file not set by the task; not checked)

Leftovers and checks:

- `mail/spamassassin.yml` assumes Dovecot-era paths and tools (`/var/vmail`, `--username=vmail`, `/var/mail/SpamToJunk.sieve`, `sievec`); belongs to the Cyrus sieve item in [role](todo/role.md)
- dead code: the commented `dsconf` blocks in `ldap/main.yml` and a `TODO` in `kolab/add_kolab_user.yml`; the PostfixAdmin install task and the commented SQL block in `mail/postfix.yml` were removed on 2026-11-30 (see [role](todo/role.md)); the large commented ACME block in `tasks/security/ssl.yml` (read 2026-12-08)
- order: Kolab runs before `mail/postfix.yml`, so `postconf -e` may overwrite what Kolab set in `main.cf`; check on a server
- `kolab/add_kolab_user.yml` still writes `mail` and `alias` from `user.name` and `user.aliases`, not from the generated addresses (open item in [addresses](todo/addresses.md))
- WireGuard IPv6: the tasks derive the server address from the pool with `regex_replace(':0$',':1')`, which does nothing for a pool that ends in `::`; the pool format is not known (seen 2026-12-08); the DNSDist template handles a pool that ends in `:` or `:0` only
- other YAML written from a text template: not searched; only `recursor.conf` is known (found 2026-12-08)
- the recursor serves `/etc/hosts` (`export_etc_hosts`), which holds the WireGuard names of `poweradmin.vpn.<domain>`, to every source that reaches it; DNSDist lets only the internal sources through (seen 2026-12-08 in the views test)
- `tasks/dns/poweradmin.yml` downloads PowerAdmin 3.4.2 on every run and renames the directory with `mv`; the DKIM and the ACME TXT tasks restart `pdns`, `pdns-recursor` and `dnsdist` on every run (read 2026-12-08, not run)
- `tasks/security/antivirus.yml` and `aide.yml` run `freshclam`, `sa-update -D` and `aide -u` on every run and report changed by exit code (read 2026-12-08, not changed)
- read 2026-12-08 for the Ansible-native review (not counted in the 37 above, the count was not updated): `tasks/systemd/autorestart.yml`, `failure_notification.yml`, `tasks/wireguard/main.yml` and `generate_wireguard_keys.yml`; not yet read in `tasks/wireguard/`: `define_vpn_clients.yml` (read for the pool check), `detect_legacy_postfixadmin.yml`, `dns_records.yml`, `gather_wireguard_config_sections.yml`, `read_wireguard_config.yml`

## Working rules of the owner

- keep the non-Horde changes of `main`
- the test order and the local overrides are in `AGENTS.md`

## Resume prompt

In `suhancz/ansible-mailserver`, work on `feature/kolab` (draft PR #65). Read `suhancz/ai-agent-config` first, then `AGENTS.md` (its local overrides win), then this index, then only the category files the task touches, each whole. Read the CI logs of the head commit and close proven in-progress items; first the quick tests `dns-ready`, `https-gate` and `task-review` (their YAML was fixed), then `test-pdns-recursor.json` (the summary lists a failed `dns-views` check), then the ACME test and the container job: the task `Find the nameservers of the ACME names` of `tasks/dns/wait_for_dns.yml` prints the status of every hop when it fails, and `tasks/kolab/php_kolabformat.yml` rebuilds `php-kolabformat` and `php-kolab` (7062ca0b; read what the warning or the PHP check says); then the backup tests, then the SSH twins; check that the Checkov failure on `wait_for_dns.yml` and the Prettier finding on `tests/dns_ready.yml` are gone from the lint run (if the inline skip is ignored, move it to `.github/linters/.checkov.yaml`). Then check the HTTPS gate in the ACME or container log: the tasks of `tasks/httpd/force_https.yml` must pass, the redirect must answer 301, and a warning from the task that lists plain HTTP URLs of this server names the Kolab files that need HTTPS. The JSON logs show only the first 25 KB through the connector; the part after it is not readable. The container deployment (request 2) has a first version and a job that is not blocking yet: read its log, fix what it shows, and make it blocking before the merge; then backup and restore stages 2 and 3. For the Ansible-native review, read the task files not yet read (see the findings; the count of 19 was not updated), one at a time, convert only what a module replaces safely and fix the mistakes that the reading shows. A CI test for the VPN (two container peers ping each other through the server) is still to do. Do not call backups working until a backup and restore ran in CI.
