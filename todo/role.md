# Role: items from the start

[Index](../TODO.md)

- [ ] in progress: fix Roundcube login; draft fix (2026-11-29, cc4a4e4): the "Enable domains" block of `tasks/kolab/main.yml` no longer deletes and recreates the domain entry in `cn=kolab,cn=config`; `ldap_attrs` sets `associatedDomain` exactly and keeps the other attributes; the cause is unproven (no server log read); no test runs the task, the syntax check only parses it; missing: the server checks (`/var/log/roundcubemail/errors.log`, `kolab-saslauthd` and `cyrus-imapd` journals, `ldapsearch` of the domain entry, `testsaslauthd`), and the `labels.inc` pattern `username`, which is too broad, is unchanged
- [ ] in progress: fix mail sending via Postfix; draft fix (2026-11-29, cc4a4e4): `mydestination_3.cf` no longer gets a `domain =` line that points at itself, and a task removes an existing one; the cause is unproven; no test runs the tasks; missing: the server checks (`postqueue -p`, `journalctl -u postfix`, `postconf -n` for SASL, `content_filter` and `authorized_submit_users`, the ports 10024, 587 and 465 listening, `grep '^domain' /etc/postfix/ldap/mydestination_3.cf`); other suspects: amavis on 10024, `policyd-spf`, `postgrey`, no `smtpd_sasl_*` options in the role
- [ ] if possible, make `adduser` and the like work on LDAP
- [ ] remove PostfixAdmin from `feature/kolab` without changing `main`; redirect the old Apache admin URL to the Kolab admin page and apply the admin-page IP restrictions from `main` to both URLs. Verify that allowed clients reach Kolab and disallowed clients cannot access it directly or via the old URL. Note that PostfixAdmin Fetchmail was configured on `main`, but live use and Kolab parity have not been verified.
- [ ] sieves, SSL, DKIM, DMARC for Cyrus
- [ ] clean up code; enable VALIDATE_JSCPD in <.github/workflows/linter.yml>
