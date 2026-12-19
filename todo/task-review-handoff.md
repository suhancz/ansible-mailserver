# Task review handoff — 2026-12-10

Branch: `feature/kolab`. Last reviewed commit: `6d36ad6`. Keep fixes in separate commits and confirm each write.

## Completed implementation (not runtime sign-off)

- Shared controller lists: `install.sh` local and remote bootstrap (`a2cf62e`), early Dockerfile copies (`06f7690`), target installs tagged `always` (`61922b6`), removal of `python3-ldap` from the base list (`b34cc62`), Python 3.12 list consolidation and deletion (`0ceaf2e`, `ba4ea25`), and SSSD CI container bootstrap (`bc9432e`).
- Role fixes: Kolab alias map rebuild guard, restart and config edits (`81b37a1`); DNF builddep change reporting (`65addd7`); Postfix HELO/RBL missing map recovery (`9f7fe6f`); nscd per-database matching (`6d36ad6`). The Roundcube username-label regular expression edit is implemented; the Roundcube login itself is not verified.

## High urgency: finish Ansible-native task review

- [ ] `tasks/kolab/main.yml`: inspect the pinned Roundcube, forwarding and catchall scripts; replace equivalent operations with modules. Verify safe first-run detection and credential handling for `setup-kolab`. Keep guarded commands where no equivalent exists. Check Apache directive placement and the Python regular expression used in `81b37a1`.
- [ ] `tasks/kolab/options.yml`, `php_kolabformat.yml`, `rebuild_kolab_package.yml`: review Manticore setup, PHP probes and RPM building; keep required commands guarded and test their change reporting. Review build privileges and local RPM signature handling separately.
- [ ] `tasks/kolab/add_kolab_user.yml`: preserve `no_log` and keep shadow hashes out of cached facts. Test LDAP filter rendering before changing escaping; earlier proposed escape fixes were withdrawn.
- [ ] `tasks/ldap/main.yml`, `certificate.yml`, `sudo_ssh.yml`: finish review of PAM/NSS ownership, certificate reload and LDAP tools. Validate authselect migration on AlmaLinux 8 before removing edits; verify fresh and upgraded hosts, local and LDAP logins, and sudo. Keep `sshd -t` validation before reload. Read on 2026-12-10, nothing to change: `schema.yml`, `wheel.yml`, `add_admin_user_to_ldap_groups.yml`. `run_ldap_tool.yml` had no caller and was removed in `069cbeb8e`.
- [ ] `tasks/mail/postfix.yml`, `dkim.yml`, `spamassassin.yml`, `imapsync.yml`: use modules for state and file checks; retain purpose-built commands where no module is equivalent. Both `tasks/systemd/` helpers were reviewed and already use native modules.

## Other findings and verification

- [ ] Check CI, lint and container build for the changes above; test fresh and repeat runs. Check SSSD CI scripts for duplicate or incompatible tooling setup. Search an actual feature-branch checkout for obsolete `python312.txt` and `python3-ldap` references; default-branch search does not verify this branch.
- [ ] Check nscd matching against indented stock lines and configs previously edited by the buggy task; verify an unchanged second run. Check whether SSSD needs StartTLS with its LDAPS URI and plan a least-privilege SSSD bind account and independent DynDNS credentials.
- [ ] Test Postfix maps with missing/stale databases and explicitly empty lists; review repeat-run submit-user accumulation, literal empty EHLO setting and stale managed aliases. Check DKIM table modes and retire stale IMAP timers when options are disabled.
- [ ] Continue with unread LDAP helpers first, then `tasks/misc/`, `tasks/backups/` and `tasks/ci_*.yml`. Keep Roundcube login, mail delivery and other runtime acceptance items open until verified.
