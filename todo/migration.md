# Migration: Horde to Kolab in place

[Index](../TODO.md)

Add an opt-in migration. Export locally before removing Horde or Dovecot; keep remote imapsync separate.

Rule (owner, 2026-11-30): redirects and links to old services exist only on a server where that old service existed before. A new deployment gets none. Every migration in this repository follows it: detect the old service on the target server (its install directory or its deployed config), set a fact, and make the redirect, its Apache config and its DNS records depend on that fact; each one needs a test that runs the detection on a clean host and on a host with the old service. Checked on 2026-11-30 by reading the code (nothing was run): the only migration redirect is the one of the old PostfixAdmin address, which now follows the rule (see [role](role.md)). Read: all files of `tasks/dns/`, `defaults/main.yml` (`default_dns_records`), `templates/pdns-recursor/basic.rpz.j2`, `tasks/wireguard/main.yml`, `tasks/main.yml`, `tasks/httpd/main.yml`, `tasks/httpd/webdav.yml`, `tasks/security/fail2ban.yml`, `tasks/kolab/main.yml`, `kolab_auth.yml` and `build_ldap_aliases.yml`, and in `templates/httpd/` the files `domain-le-ssl`, `wildcard-le-ssl`, `kolab`, `kolab-le-ssl`, `postfixadmin`, `postfixadmin-le-ssl`, `webdav`, `webdav-le-ssl`, `vpn-le-ssl`, `dyndns-le-ssl`, `clientip-le-ssl`, `poweradmin` and `poweradmin-le-ssl`. Result: no file creates a record, a hosts entry, an rpz entry, an alias or a redirect for an old service unconditionally; the only `postfixadmin` mentions left outside the conditional tasks were comments, which removal step 2 (06727e6) deleted. The remaining redirects in these files are not migration redirects: the HTTP to HTTPS redirects of every vhost, the catch-all redirect in `wildcard-le-ssl.conf.j2`, the DynDNS and client-IP endpoint redirects, and the `autodiscover` alias in `kolab-le-ssl.conf.j2`. Every zone also gets a wildcard `*` CNAME to the zone name, so any old hostname resolves on every server; that is not a migration record, and a new deployment answers such names with the catch-all vhost. `tasks/kolab/main.yml` sets mail aliases (`abuse`, `postmaster`, `vpn` and others) and domain aliases for custom domains; these are current features, not old-service aliases. The Horde redirects below are not built yet and must follow the rule when they are. Not read: `templates/httpd/vpn.conf.j2`, `dyndns.conf.j2` and `clientip.conf.j2` (small HTTP to HTTPS redirects of the same kind as the ones read), `tasks/kolab/add_kolab_user.yml` (read earlier, not for redirects), and the tasks outside `dns`, `httpd`, `kolab`, `security/fail2ban.yml` and `wireguard`.

## In-place 2.x → 3.x upgrade

Owner decisions (2026-12-15): upgrade the 2.x machine (2.7.2: Horde, Dovecot, PostfixAdmin) to 3.x (Kolab, Cyrus, LDAP) on the same host; migrate everything (mail, calendars, tasks, contacts, notes). The migration is a one-time use; the backups are the lasting need: see [backups](backups.md) for the usable backup, restore and tag work, which comes first. Remote imapsync stays optional and separate.

- [ ] Inventory the deployed 2.x version, services, endpoints and disk space; rehearse on a copy before touching production.
- [ ] Before cutover, verify a recoverable off-host backup of legacy Maildirs, Horde and PostfixAdmin databases and configs, and other service data. Hold or defer mail delivery during cutover and run a final delta before switching.
- [ ] Provide `upgrade` runs with component tags next to the backup-only and restore-only runs of [backups](backups.md).
- [ ] Gate cleanup on per-user IMAP content reconciliation (folder mapping, message identity and multiplicity, dates and flags), authenticated TLS list/select/fetch, SMTP delivery into Cyrus, and verification of migrated groupware. Failed or stale verification blocks cleanup.
- [ ] Legacy Maildir deletion is a separate opt-in step after the final archive is verified restorable. Archive retention defaults to 30 days after cleanup, configurable. Cover the full upgrade and a failed-verification cleanup attempt in CI.

Open questions:

- Deployed 2.x version, account and alias mapping, password-hash compatibility; the authentication method for the migration if hashes cannot be reused.
- Local mail import method and Horde export path; how Kolab represents notes, wiki pages, shared collections and their permissions; which legacy filters can be activated safely.
- Rollback storage, cutover window, and retention of the database dumps (separate from the Maildir archive).

## Data migration

- [ ] Dump the Horde database before removal.
- [ ] Migrate the email aliases of the 2.x machine too (owner, 2026-12-15): export every alias and its target from the 2.x system before the upgrade, import them into the 3.x mail setup, and show that each old alias delivers to the same recipients afterwards (a test with sample aliases, and a comparison of the exported list with the imported one). Open: where 2.x keeps its aliases (read on `main`; the PostfixAdmin install and its Postfix SQL maps are deleted on this branch), where 3.x keeps them (see [addresses](addresses.md) and `tasks/kolab/build_ldap_aliases.yml`), and how aliases of several domains, catch-all aliases and aliases that point to a remote address map over. Not started.
- [ ] Preserve Dovecot Maildirs. Import with IMAP APPEND, retaining dates and flags and mapping folder names, separators and special-use folders.
- [ ] Back up CalDAV calendars and tasks and CardDAV contacts per user; import into iRony and verify counts.
- [ ] Back up notes, wiki pages and Ingo/Sieve filters. Verify migrated filters separately before activating them in Cyrus.
- [ ] Make imports repeatable, retain backups, stop before removal if an export fails, and rehearse rollback on a copy of the server.
- [ ] Unit-test Maildir and DAV migration in CI and rehearse full migration.

## Compatibility is a cutover requirement

- [ ] Inventory every replaced service and every endpoint used by existing clients. Record the old hostname, port, transport, TLS mode and certificate name, authentication and username format, path or resource identifier, replacement, compatibility mechanism and test. Use deployed configs, discovery records and logs; repository defaults are only a starting point.
- [ ] Prefer serving the existing endpoint in the replacement. Use DNS aliases, service discovery records, native listeners, resource mappings or a protocol-aware legacy frontend as appropriate. Do not require client reconfiguration where a compatible endpoint can be retained. Record any unavoidable exception and its migration steps before cutover.
- [ ] Dovecot to Cyrus: retain deployed IMAP hostnames, ports, TLS modes and login semantics. Check LIST, SELECT, folders, flags, and client resync if UIDVALIDITY changes. Preserve POP3 and ManageSieve where previously offered; verify POP3 UIDL behavior and uploaded and active Sieve scripts separately.
- [ ] Verify legacy SMTP submission, authentication, relay policy and Postfix-to-Cyrus delivery; preserve discovery records and certificate names.
- [ ] Horde browser URLs: redirect known pages to their Kolab equivalents, only on servers where Horde existed before (owner rule above). Restrict the login fallback to browser routes.
- [ ] DAV, ActiveSync and Autodiscover: preserve existing hostnames and paths through native handlers or internal HTTP routing. Verify methods, bodies, authentication, stored DAV collection URLs and sync behavior, not just discovery or HTTP status. Do not assume redirect support.
- [ ] Lint changed files, validate rendered configs, and add regression tests that connect to legacy endpoints using the original settings and perform authenticated operations. Run real-client smoke tests before cutover.

## First inventory pass: verified in main

`templates/httpd/horde-le-ssl.conf.j2` serves `horde.<domain>` and `autodiscover.<domain>` with templated custom-domain aliases. It routes `/Microsoft-Server-ActiveSync`, `/autodiscover/autodiscover.xml`, `/Autodiscover/Autodiscover.xml` and `/AutoDiscover/AutoDiscover.xml` to Horde `rpc.php` and rewrites requests under `/rpc`. Use those as regression inputs. Verify actual DAV collection URLs and deployed mail listeners next.
