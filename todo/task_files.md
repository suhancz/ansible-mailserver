# Task files: review state

[Index](../TODO.md) | [CI](ci.md)

State of 2026-12-10, `feature/kolab` at cb4e6d9d1. One row per file of `tasks/` (96 files; two rows added 2026-12-15). The column says what the notes of `todo/ci.md` name for the file; it does not say that the file is free of mistakes.

- Read: the file was read for the review of commands that have a module. Only files named in the notes are listed as read. The earlier count `37 of 56` named no files, so it cannot be rebuilt; files read before 2026-12-09 and not named show as Not named.
- Changed or Written: a commit touched the file; that is not a read of the whole file for the review.
- Run by: a test runs the real file with test data.
- Not named: no note names the file. Read these next.

Counts: 25 Read, 17 Changed, Written or Run by, 54 Not named.

| File                                                   | State                                                                         |
| ------------------------------------------------------ | ----------------------------------------------------------------------------- |
| `tasks/backups/backup_before_deploy.yml`               | Read (command review, no date)                                                |
| `tasks/backups/backup_units.yml`                       | Changed 4274cb2, 183f649 (timers); not read for the review                    |
| `tasks/backups/main.yml`                               | Not named                                                                     |
| `tasks/backups/restore.yml`                            | Not named                                                                     |
| `tasks/backups/restore_archive.yml`                    | Not named                                                                     |
| `tasks/backups/restore_service_tarball_backup.yml`     | Not named                                                                     |
| `tasks/ci_dyndns_endpoint.yml`                         | Not named                                                                     |
| `tasks/ci_ldap_dyndns_account.yml`                     | Not named                                                                     |
| `tasks/ci_ldap_schema.yml`                             | Not named                                                                     |
| `tasks/ci_ldap_sudo_ssh.yml`                           | Not named                                                                     |
| `tasks/dns/add_dns_record.yml`                         | Changed dd0a66e (idempotent records); not read for the review                 |
| `tasks/dns/configure_dyndns_subdomain.yml`             | Not named                                                                     |
| `tasks/dns/create_default_cname_records.yml`           | Not named                                                                     |
| `tasks/dns/delete_dns_record.yml`                      | Not named                                                                     |
| `tasks/dns/dns_records.yml`                            | Not named                                                                     |
| `tasks/dns/dnsdist.yml`                                | Changed 38c6cb99 (health check)                                               |
| `tasks/dns/dyndns.yml`                                 | Not named                                                                     |
| `tasks/dns/dyndns_endpoint.yml`                        | Not named                                                                     |
| `tasks/dns/fill_default_dns_records.yml`               | Not named                                                                     |
| `tasks/dns/local_dns_cache.yml`                        | Not named                                                                     |
| `tasks/dns/main.yml`                                   | Not named                                                                     |
| `tasks/dns/pdns.yml`                                   | Not named                                                                     |
| `tasks/dns/pdns_recursor.yml`                          | Not named                                                                     |
| `tasks/dns/pdns_recursor_config.yml`                   | Changed d8a12a6 (YAML configuration)                                          |
| `tasks/dns/poweradmin.yml`                             | Named (the `mv` is kept as a command)                                         |
| `tasks/dns/poweradmin_check.yml`                       | Not named                                                                     |
| `tasks/dns/propagate_dkim_txt_records.yml`             | Not named                                                                     |
| `tasks/dns/propagate_ssl_txt_records.yml`              | Not named                                                                     |
| `tasks/dns/record_fqdn.yml`                            | Not named                                                                     |
| `tasks/dns/record_state.yml`                           | Not named                                                                     |
| `tasks/dns/wait_for_dns.yml`                           | Changed 38c6cb99 (diagnosis)                                                  |
| `tasks/httpd/force_https.yml`                          | Changed (HTTPS gate, 646152d2)                                                |
| `tasks/httpd/main.yml`                                 | Read 2026-12-09                                                               |
| `tasks/httpd/render_http_vhosts.yml`                   | Not named                                                                     |
| `tasks/httpd/userhosts.yml`                            | Not named (file added after the table of 2026-12-10)                          |
| `tasks/httpd/webdav.yml`                               | Read 2026-12-09; changed bf2ff424                                             |
| `tasks/kolab/add_kolab_user.yml`                       | Not named                                                                     |
| `tasks/kolab/build_ldap_aliases.yml`                   | Not named                                                                     |
| `tasks/kolab/kolab_auth.yml`                           | Not named                                                                     |
| `tasks/kolab/main.yml`                                 | Not named                                                                     |
| `tasks/kolab/options.yml`                              | Not named                                                                     |
| `tasks/kolab/php_kolabformat.yml`                      | Changed 7062ca0b                                                              |
| `tasks/kolab/rebuild_kolab_package.yml`                | Changed 7062ca0b                                                              |
| `tasks/ldap/add_admin_user_to_ldap_groups.yml`         | Not named                                                                     |
| `tasks/ldap/certificate.yml`                           | Not named                                                                     |
| `tasks/ldap/dyndns_account.yml`                        | Not named                                                                     |
| `tasks/ldap/ftp_group.yml`                             | Written 2026-12-10 (41f3275d2); not run on a host                             |
| `tasks/ldap/main.yml`                                  | Not named                                                                     |
| `tasks/ldap/postfix.yml`                               | Not named                                                                     |
| `tasks/ldap/schema.yml`                                | Not named                                                                     |
| `tasks/ldap/sudo_ssh.yml`                              | Not named                                                                     |
| `tasks/ldap/tls_clients.yml`                           | Not named                                                                     |
| `tasks/ldap/userhost_account.yml`                      | Not named (file added after the table of 2026-12-10)                          |
| `tasks/ldap/wheel.yml`                                 | Not named                                                                     |
| `tasks/mail/dkim.yml`                                  | Read 2026-12-09                                                               |
| `tasks/mail/dmarc.yml`                                 | Read 2026-12-09                                                               |
| `tasks/mail/imapsync.yml`                              | Read 2026-12-09                                                               |
| `tasks/mail/imapsync_first_run.yml`                    | Not named                                                                     |
| `tasks/mail/postfix.yml`                               | Read, then read again for the fixes (89e7f590)                                |
| `tasks/mail/spamassassin.yml`                          | Read, then read again for the fixes                                           |
| `tasks/mail/user_mail_alias.yml`                       | Not named                                                                     |
| `tasks/main.yml`                                       | Not named                                                                     |
| `tasks/mariadb/create_mariadb_schema.yml`              | Read 2026-12-09 (three of the four mariadb files; the notes do not say which) |
| `tasks/mariadb/fill_mariadb_data.yml`                  | Read 2026-12-09 (three of the four mariadb files; the notes do not say which) |
| `tasks/mariadb/ldap_login.yml`                         | Read 2026-12-09; changed 5aab3298                                             |
| `tasks/mariadb/main.yml`                               | Read 2026-12-09; changed 4b705fbc                                             |
| `tasks/misc/ftp.yml`                                   | Written 2026-12-10 (f33b08911 and the nftables work); not run on a host       |
| `tasks/misc/generate_addresses.yml`                    | Not named                                                                     |
| `tasks/misc/mongodb.yml`                               | Read 2026-12-09                                                               |
| `tasks/misc/normalize_users.yml`                       | Changed 2026-12-10 (837081c3b); `tests/normalize_users.yml` not run           |
| `tasks/misc/redis.yml`                                 | Read 2026-12-09                                                               |
| `tasks/os/main.yml`                                    | Read 2026-12-09; changed 48d090c10                                            |
| `tasks/os/packages.yml`                                | Read 2026-12-09; changed b7923df                                              |
| `tasks/os/python.yml`                                  | Read 2026-12-09                                                               |
| `tasks/os/users.yml`                                   | Read 2026-12-09                                                               |
| `tasks/security/aide.yml`                              | Not named                                                                     |
| `tasks/security/aide_update.yml`                       | Not named                                                                     |
| `tasks/security/antivirus.yml`                         | Read 2026-12-09; changed 4b705fbc                                             |
| `tasks/security/certificates_to_issue.yml`             | Not named                                                                     |
| `tasks/security/changed_certificates.yml`              | Not named                                                                     |
| `tasks/security/fail2ban.yml`                          | Read, then read again for the fixes                                           |
| `tasks/security/firewall.yml`                          | Read 2026-12-09; changed 4b705fbc                                             |
| `tasks/security/lego_names.yml`                        | Not named                                                                     |
| `tasks/security/ssl.yml`                               | Not named                                                                     |
| `tasks/systemd/autorestart.yml`                        | Not named                                                                     |
| `tasks/systemd/failure_notification.yml`               | Not named                                                                     |
| `tasks/wireguard/check_client_addresses.yml`           | Run by `tests/wireguard_addresses.yml` (b586c450)                             |
| `tasks/wireguard/define_vpn_clients.yml`               | Run by `tests/wireguard_addresses.yml` (b586c450)                             |
| `tasks/wireguard/detect_legacy_postfixadmin.yml`       | Not named                                                                     |
| `tasks/wireguard/dns_records.yml`                      | Changed (shared address facts, b586c450); not read for the review             |
| `tasks/wireguard/gather_wireguard_config_sections.yml` | Read 2026-12-09                                                               |
| `tasks/wireguard/generate_wireguard_keys.yml`          | Read 2026-12-09; changed 48d090c10                                            |
| `tasks/wireguard/main.yml`                             | Read 2026-12-09                                                               |
| `tasks/wireguard/pool_addresses.yml`                   | Run by `tests/wireguard_addresses.yml` (b586c450)                             |
| `tasks/wireguard/qr_code.yml`                          | Written 32dccbc; run by `tests/wireguard_qr.yml` (never run)                  |
| `tasks/wireguard/read_wireguard_config.yml`            | Read 2026-12-09                                                               |
