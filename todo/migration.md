# Migration: Horde to Kolab in place

[Index](../TODO.md)

Add an opt-in migration that exports data locally before removing Horde or Dovecot. Keep remote imapsync as a separate path.

## Data migration

- [ ] Dump the Horde database before removal.
- [ ] Preserve Dovecot Maildirs; import to Cyrus with IMAP APPEND, retaining dates and flags and mapping folders, hierarchy separators and special-use names.
- [ ] Export calendars, tasks and contacts with CalDAV/CardDAV to per-user backups; import into iRony and verify counts.
- [ ] Back up notes, wiki pages and Ingo/Sieve filters; do not assume the filters are active in Cyrus.
- [ ] Make the import repeatable; stop before removal on export failure, retain backups and rehearse rollback on a copy.
- [ ] Unit-test Maildir and DAV migration in CI; rehearse the full migration on a copy of the actual server.

## Legacy client compatibility

- [ ] Inventory every replaced service against the old deployment and access logs. Record hostname, port, TLS mode, authentication, protocol or HTTP method, path and replacement. Keep existing endpoints where supported; document any required client reconfiguration explicitly.
- [ ] Web: map known Horde browser URLs to their Kolab equivalents. Restrict the login fallback to browser routes; do not send protocol requests to a login page.
- [ ] DAV, ActiveSync and Autodiscover: preserve existing hostnames, certificates and paths. Route internally to the matching handler where possible; verify authentication, request bodies and methods rather than relying on HTTP redirects. Test stored DAV collection URLs, not just discovery.
- [ ] Dovecot to Cyrus: preserve deployed IMAP endpoints, including implicit TLS and STARTTLS as applicable. Verify login, LIST, SELECT and flags; assess UIDVALIDITY changes and client resync. Preserve POP3 and ManageSieve only where previously offered and supported; test POP3 UIDL and active scripts separately.
- [ ] Verify existing SMTP submission, relay policy and Postfix-to-Cyrus local delivery; check discovery records and certificate names. Do not redirect TCP mail protocols through Apache.
- [ ] Lint changed files and validate rendered Apache config. Add CI cases for legacy HTTP and mail endpoints, including authenticated operations, then run real-client smoke tests before cutover.

## First inventory pass: verified in main

The HTTPS template `templates/httpd/horde-le-ssl.conf.j2` serves `horde.<domain>` and `autodiscover.<domain>`, with templated custom-domain aliases. It routes `/Microsoft-Server-ActiveSync`, `/autodiscover/autodiscover.xml`, `/Autodiscover/Autodiscover.xml` and `/AutoDiscover/AutoDiscover.xml` to Horde `rpc.php` and rewrites requests under `/rpc`. These are regression test inputs, not proof of compatibility. Next: check rendered aliases and deployed logs for actual DAV collection URLs and mail listeners, then match each route to the Kolab configuration.
