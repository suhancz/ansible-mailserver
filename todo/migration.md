# Migration: Horde to Kolab in place

[Index](../TODO.md)

Add an opt-in migration. Export locally before removing Horde or Dovecot;
keep remote imapsync separate.

## Data migration

- [ ] Dump the Horde database before removal.
- [ ] Preserve Dovecot Maildirs. Import with IMAP APPEND, retaining dates
  and flags and mapping folder names, separators and special-use folders.
- [ ] Back up CalDAV calendars and tasks and CardDAV contacts per user;
  import into iRony and verify counts.
- [ ] Back up notes, wiki pages and Ingo/Sieve filters. Verify migrated
  filters separately before activating them in Cyrus.
- [ ] Make imports repeatable, retain backups, stop before removal if an
  export fails, and rehearse rollback on a copy of the server.
- [ ] Unit-test Maildir and DAV migration in CI and rehearse full migration.

## Compatibility is a cutover requirement

- [ ] Inventory every replaced service and every endpoint used by existing
  clients. Record the old hostname, port, transport, TLS mode and certificate
  name, authentication and username format, path or resource identifier,
  replacement, compatibility mechanism and test. Use deployed configs,
  discovery records and logs; repository defaults are only a starting point.
- [ ] Prefer serving the existing endpoint in the replacement. Use DNS aliases,
  service discovery records, native listeners, resource mappings or a
  protocol-aware legacy frontend as appropriate. Do not require client
  reconfiguration where a compatible endpoint can be retained. Record any
  unavoidable exception and its migration steps before cutover.
- [ ] Dovecot to Cyrus: retain deployed IMAP hostnames, ports, TLS modes and
  login semantics. Check LIST, SELECT, folders, flags, and client resync if
  UIDVALIDITY changes. Preserve POP3 and ManageSieve where previously offered;
  verify POP3 UIDL behavior and uploaded and active Sieve scripts separately.
- [ ] Verify legacy SMTP submission, authentication, relay policy and
  Postfix-to-Cyrus delivery; preserve discovery records and certificate names.
- [ ] Horde browser URLs: redirect known pages to their Kolab equivalents.
  Restrict the login fallback to browser routes.
- [ ] DAV, ActiveSync and Autodiscover: preserve existing hostnames and paths
  through native handlers or internal HTTP routing. Verify methods, bodies,
  authentication, stored DAV collection URLs and sync behavior, not just
  discovery or HTTP status. Do not assume redirect support.
- [ ] Lint changed files, validate rendered configs, and add regression tests
  that connect to legacy endpoints using the original settings and perform
  authenticated operations. Run real-client smoke tests before cutover.

## First inventory pass: verified in main

`templates/httpd/horde-le-ssl.conf.j2` serves `horde.<domain>` and
`autodiscover.<domain>` with templated custom-domain aliases. It routes
`/Microsoft-Server-ActiveSync`, `/autodiscover/autodiscover.xml`,
`/Autodiscover/Autodiscover.xml` and `/AutoDiscover/AutoDiscover.xml` to
Horde `rpc.php` and rewrites requests under `/rpc`. Use those as regression
inputs. Verify actual DAV collection URLs and deployed mail listeners next.
