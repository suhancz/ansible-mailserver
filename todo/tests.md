# Tests: a CI test per change

[Index](../TODO.md) · [CI jobs and results](ci.md)

Owner rule: every change of server behavior gets a CI test in the same commit (also in `AGENTS.md`). Before every commit, name the functionality and the test. Record any gap in the commit message and here. Full-deployment backups and restores (request 1, stages 2 and 3) follow the deployment work (request 2).

Test retention (owner, 2026-12-09): keep all tests on `main` after merging `feature/kolab`. Full-deployment tests supplement existing tests, including focused and dummy-service tests; they do not replace them. Change a test only when the behavior or contract it verifies changes, not merely because the branch merged or broader coverage was added.

## Deployment and restore

- [ ] request 2: the non-blocking systemd AlmaLinux 8 deployment job exists (`tests-container.yml`, `tests/container_deploy.sh`). Still needed: a green full deployment on the branch head, a second converge with no changes, and checks for login, mail delivery, redirects, DNS and TLS. Publish masked logs to `ci-results` and make the job blocking before merging PR #65. See [CI](ci.md) for historical failures and current verification gaps.
- [ ] request 1, stages 2 and 3: after request 2, test real MariaDB (`mariabackup`, `--prepare`, `--copy-back`, password file), Directory Server (`dsconf backup create`, `dsctl bak2db`, instance `mailserver_hostname`), and Cyrus (mailbox list dump and test mailbox restore); then validate every backup service and restore on the full deployment. See [backups](backups.md).
- [x] request 1, stage 1: dummy-service test (`c8187f5`, `bd51374`; `tests/backups_functional.yml`, `tests/backup_restore_one.yml`). Covers archives, retention, repeat runs and restore through the role; passed on `bd51374` and `024dc51` (`ok=80 failed=0`). Keep it alongside full-deployment tests, including on `main` after the merge.
- [x] shared tarball list `backup_tarball_services` in `vars/backup_services.yml`: both the role and the test consume it; the test requires sample files for each service. Verified for ten services on `024dc51`.

## Shared checks and gaps

- [ ] before every commit: name the functionality and covering test, record any gap here, and update the status files in the same commit.
- [ ] deployment coverage: the four Cyrus restore-path cases passed in CI on `f81676d`; they verify archive selection with dummy services and sample files, not mailbox recovery. The backup password-file write, backup mount, real LDAP/MariaDB/Cyrus/Kolab restore, and live service-loop behavior still need verification. The Kolab domain-entry `ldap_attrs` change and LDAP map generation (`cc4a4e4`) need runtime coverage; the focused Postfix cleanup workflow passed on `8feefba` (job status only).
- [ ] OS/package coverage: the container run on `0cc9facc` got past `package_facts` with Python 3.12. Add focused coverage for `php-kolabformat` detection, `.el7` removal on seeded and clean hosts, and the package-failure path after removal of the CentOS vault rescue. For `35cd532`, check supplied and omitted OS passwords, preservation of existing credentials, admin and non-admin group handling, and a no-change second run. Results for that commit have not been verified.
- [ ] one test per area: run individual tests until the full deployment works, then also run them against it; close only with CI evidence.
- [x] existing checks: username and address derivation, whole-role syntax, and unit tests for `files/misc/ascii_name.py`.
- [x] backup template test (`tests/backup_templates.yml`): green on `eca7618`, `5fa138a` and `bd51374`.

## Area tests

- [ ] users, LDAP entries and mail addresses: derivation is tested; LDAP writes are not verified.
- [ ] MariaDB setup and schema: the third and fourth plays in `tests/native_modules.yml` add static checks for the task fixes and LDAP login; no results verified for the new checks. Verify schema/setup and a real PAM/SSSD login, including SELinux on a deployed host (issue #72).
- [ ] Postfix, aliases and sender rules: [Postfix regression workflow](../.github/workflows/postfix-config.yml) passed all three tests on `c43e3c0` ([run](https://github.com/suhancz/ansible-mailserver/actions/runs/46660951532)): removal of the self-referencing LDAP-map line with a no-change rerun; `main.cf` settings and stable `postconf -n`; and loopback SMTP sender/HELO behavior with the actual whitelist tasks. The test exposed the boolean `smtpd_helo_required = True` rendering bug, fixed in that commit. The log also showed a missing `rbl_override.db`; confirm the current defaults and map-creation conditions. Still open: real LDAP lookups, SASL, DNS-based rules, recipients/SPF/RBL/Postgrey, aliases, SpamAssassin, role-driven restart and outbound delivery. The newer `postfix-tasks` job (`e53c603a`, fixes in `89e7f590`) is recorded in [CI](ci.md); its results are unverified.
- [ ] Kolab install and login through the Kolab API.
- [ ] Apache virtual hosts and TLS: `https-gate` and the WebDAV PAM checks in `native-modules` and `task-review` cover configuration, not live authentication. Verify served TLS and redirects, WebDAV and VPN website logins with LDAP available and with cached credentials during an outage, and Apache SELinux access. ACME jobs have exercised the deployment path, but successful end-to-end issuance and the server-side `ansible_env.HOME` branch of the LEGO environment task remain unverified.
- [ ] DKIM and DMARC (`tasks/mail/dkim.yml`, `dmarc.yml`).
- [ ] DNS and DynDNS: ACME/container jobs exercised `public_dns: "yes"` and recorded failures; focused coverage for both `public_dns` settings and the `/etc/resolv.conf` guard is still open. The container run on `dd5fac10` got past the recursor `/etc/hosts` task with `unsafe_writes`. See [CI](ci.md) for DNSDist/recursor and ACME evidence.
- [ ] WireGuard: the job `wireguard-addresses` (`b586c45`, `tests/wireguard_addresses.yml`) runs the real task files for the pool numbering (including the compressed IPv6 pool `fd00:0:1::/64`), several clients of one owner, explicit client addresses and the refusal of duplicate addresses; it also checks as text that `tasks/wireguard/main.yml` and `dns_records.yml` use the shared server addresses. It has never run: no CI result was read. `tests/httpd_redirects.yml` checks the import and the legacy PostfixAdmin DNS configuration as text; its tag-count fix expects four, not five (`2b63b51`; green on `2a1d8aa` per [CI](ci.md)). Still needed: that the templates (`server.conf.j2`, `client.conf.j2`, DNSDist) agree with the shared addresses (not read), runtime DNS gating, two peers reaching each other and the server, a duplicate check for different spellings of one IPv6 address, and a regression check for `35cd532` covering preserved keys and the final peer in the legacy parser (results not verified).
- [ ] FTP, fail2ban, firewall, AIDE and antivirus: native-module checks cover parts of the firewall and antivirus changes statically (`4b705fbc`); live behavior remains unverified.
- [ ] IMAP sync coverage is tracked under the existing area-test checklist above, not as evidence of a deployed sync: `task-fixes` (`4817d6ab`) has static IMAP checks updated for systemd timers in `97dd79f1`. Runtime sync and failure/retry handling remain unverified.
- [ ] backup and restore on running systemd against the full deployment (request 1, stages 2 and 3; see above).
- [ ] Horde-to-Kolab migration on a prepared Horde sample.
- [ ] redirects of old Horde URLs (web, CalDAV, CardDAV, push and other client URLs) to Kolab.
