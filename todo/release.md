# Release 2.8.0

[Index](../TODO.md)

Owner rules: pushes to `feature/*` only, never to `main`; no merge into `main` and no release until every item is solved; `VERSION` is raised only after the full build passes.

- [x] The variables `acme_directory`, `lego_ca_certificates` and `lego_ca_server_name` (c2e33b852, in the README). The full build of `8ab649272` (run 50541466983) got a certificate from Pebble with them: `##### certificate: ok`.
- [x] The package lists `files/dnf/*.txt` and `files/python/requirements-controller.txt` (b32eddb40, 4c6374f74). The role ran through in the same run (ok=1049, failed=0), so every package of them installed.
- [ ] in progress: reality check, first part (2026-12-18). Done:
  `docs/container.md` was referenced by the `Dockerfile` and the converge
  script but did not exist, so it is written; the README links it and this
  index; `LEGO_CA_CERTIFICATES` and `LEGO_CA_SERVER_NAME` are removed from
  `PassEnvironment` of `mailserver-converge.service` (nothing read them:
  `tasks/ssl.yml` sets them from the role variables, which the extra vars
  already give). Done when the full build confirms the ports and volumes in
  `docs/container.md`. Run 50541466983 confirmed the mail ports 25, 587
  and 993; the volumes are not confirmed.
- [ ] Reality check, second part: read every task, default, var, file and template of the role for unused files and variables. Delete one only when its exact functionality is confirmed elsewhere; otherwise record it here.
  Read so far (2026-12-20): all 28 variables of `defaults/main.yml` are
  used; of the 64 templates two are not used.
  Deleted: `templates/ssl/letsencrypt.renewal.conf.j2` and its commented-out
  task in `tasks/ssl.yml` (the certbot renewal config; lego with
  `certificate-renewal.service` renews now).
  Deleted by the owner's decision: `templates/horde/kronolith/conf.php.j2`
  and its commented-out loop entry in `tasks/horde.yml`. It was not rendered;
  the role copies `files/horde/kronolith/conf.php` instead, which differs:
  `calendars` driver `default` against `kolab`, `shareperms` `read` against
  `full`, and no `default_domain` or reminder settings.
  `files/`: all 48 files are used (a task, the `Dockerfile` or a CI
  workflow reads each one); nothing to delete.
  `handlers/main.yml`: all 28 handlers are notified by a task (the
  `Restart {{ service }}` call in `tasks/autorestart.yml` is dynamic and was
  not expanded).
  `vars/backup_services.yml`: its three variables are used
  (`backup_tarball_services`, `backup_predeploy_services`,
  `backup_restore_include`). `meta/main.yml`: all five collections are used
  (`community.dns` by `wait_for_dns.yml` and `propagate_dkim_txt_records.yml`).
  Open, not changed: `min_ansible_version: "2.9"` is far below what the role
  runs on (the latest ansible-core, see `files/python/requirements-controller.txt`).
  Tasks: 63 of 65 task files are included somewhere. The two unused ones,
  `delete_dns_record.yml` and `propagate_ssl_txt_records.yml` (only named in
  the commented certbot block of `ssl.yml`), are deleted with that block. Not
  checked: dead tasks inside active files. The other commented-out blocks
  are deleted too (RPM Fusion, Cheese, PHP 8.1 and Go in `packages.yml`, the
  PHP 8.1 lines in `horde.yml` and `handlers/main.yml`, and the old blocks
  of `ldap.yml`, `dkim.yml` and `pdns.yml`). Open: the `go-toolset` module
  and the `eclipseo/golang-ng` COPR in `packages.yml` may be obsolete now
  that lego is a package; only a full build can tell.
  Later the same day, also deleted: the PHP 5.6 comments (1e845f925); the
  old cron, PowerDNS and PowerAdmin comments (9cfded150); the commented
  Postfix SQL map and RPZ template lines (47f7ac5a5); the commented Horde
  Apache lines, with the stale localhost notes updated in
  `files/httpd/php-horde-horde.conf` and `templates/httpd/horde-le-ssl.conf.j2`
  (86ed185cf; the commented `ServerName` and `ServerAlias` of the wildcard
  vhost stay by decision); the commented `@lookup_sql_dsn` examples of
  `templates/amavisd/amavisd.conf.j2` (af6cfc2c1; one of them wrote
  `postfixadmin_db_password` into the rendered file as a comment); the
  filter `mailserver_vpn_clients` (defined, never called), `.travis.yml`,
  `tests/test.yml`, `tests/inventory` and the symlink
  `tests/roles/ansible-mailserver` (a41349222; CI runs on GitHub Actions and
  the tests use the role as `ansible_mailserver`).
  Left alone on purpose: `files/postfix/master.cf` and
  `templates/resolv.conf.j2`. The repository has no nginx configs. No full
  build or CI run covers these cleanups yet; the unit tests were last run
  in full after 9cfded150.
  Dead tasks inside active files (2026-12-20): every `register:` result and
  every `set_fact` value of `tasks/` was searched for a reader. Deleted: the
  unread `register: postfixadmin_db_state` of the schema import in
  `tasks/postfixadmin.yml`. Left: `user_info` of `tasks/os.yml` (nothing
  reads it, but a comment in `tasks/wireguard.yml` says other tasks may, so
  it stays for playbooks that use the role). Done 2026-12-20: the two `wg_peer` lines
  of `tasks/wireguard.yml` (`publickey`, `psk` of the server) are deleted;
  nothing set `wg_peer`, the server public key is computed from the private
  key and the server has no pre-shared key. Open: `mailserver_auto_restored`
  (`tasks/restore.yml`), whose reader was not found; not changed.
  Lint (2026-12-20, `ansible-lint` of the connector, not the CI config):
  `handlers/main.yml` is clean now (the `yes` values are `true`, the two
  `aide`/`mv` handlers have `changed_when: true`); `tasks/` still has about
  230 findings, almost all `yaml[truthy]` (`yes` and `no` in about 35 files,
  and in `defaults/main.yml`), about 12 `yaml[line-length]` (over 160
  characters: `poweradmin.yml`, `propagate_dkim_txt_records.yml`,
  `restore.yml`, `ssl.yml`, `wireguard.yml`, `pdns_recursor.yml`,
  `spamassassin.yml`), one `no-changed-when`, two `no-handler` and two
  `jinja`. The CI lint (super-linter, `VALIDATE_ALL_CODEBASE: false`) checks
  changed files only, so these do not show up there until a file changes.
- [x] Full build passes on `feature/release-2.8`: commit `8ab649272`,
  [run 50541466983](https://github.com/suhancz/ansible-mailserver/actions/runs/50541466983).
  The job succeeded with no failed tasks; results published 2026-12-19
  at 21:57 UTC.
- [x] Raise `VERSION` to 2.8.0, only after the full build passes: done after run 50541466983; `main` is not touched, so nothing is released.
- [ ] in progress: write the plain-language changelog of every change of 2.8 (owner rule); changelog fragments are cleaned up on the merge. A draft is in `CHANGELOG.md`: its entries come from commit messages, these notes and the file list, not from the diffs; the owner reviews it and the entries marked (to check) need a look at the code.
- [ ] in progress: check before release readiness (owner rule): the start order of every service and the fail2ban jails of every service. Read on 2026-12-19 (`tasks/fail2ban.yml`, `tests/test_service_order.py`), no code changed:
  - Jails on: sshd, selinux-ssh, the apache jails (auth, badbots, noscript, overflows, nohome, botsearch, fakegooglebot, modsecurity, shellshock), php-url-fopen, horde, postfix, postfix-rbl, sendmail-auth, sendmail-reject, dovecot, sieve, postfix-sasl, mysqld-auth, pam-generic.
  - Off in the file, as comments: vsftpd, mongodb-auth, slapd and the custom postfixadmin jail. The role installs and runs vsftpd (`tasks/ftp.yml`), so FTP logins have no jail. The postfixadmin filter is copied but its jail is off.
  - No jail at all for the WebDAV and VPN logins (PAM through httpd) or for the DNS services.
  - Start order: only the FTP passive rules are pinned by a test (handler after vsftpd, unit After=, PartOf= vsftpd). The drop-ins `dnsdist-after-dns.conf` and `pdns-recursor-after-pdns.conf` exist, but no test pins them, and the other services are not read.
  - Changed after that (tasks/fail2ban.yml): the jails are in the order of
    `tasks/main.yml`; the `postfixadmin` jail (its log file is made in
    `postfixadmin.yml`) and the `vsftpd` jail are on, and a task makes
    `/var/log/vsftpd.log` first, because a missing log file stops fail2ban.
    `slapd` and `mongodb-auth` stay off: nothing sets a log file for them.
  - Checks adjusted after build 50556615300: port 4190 is not checked or
    documented any more (`protocols = imap pop3 lmtp` in `dovecot.yml`, so the
    role never served ManageSieve; the `sieve` jail is on anyway); the WireGuard port
    (25472/udp, the default of `wireguard.listen_port`; the test, the Dockerfile
    and `docs/container.md` said 51820 before) is checked with `wg show wg0 listen-port`, because the socket is in the
    kernel and not in `ss`; `fail2ban` is a checked service; the diagnose
    output has the fail2ban journal, `fail2ban-client -t` and the log files.
  - Full build 50556615300 (86ceb5057): `fail2ban.service` is in the failed
    units, so fail2ban does not run with the two new jails. The cause is not
    known yet, because the diagnose output has no fail2ban journal.
    Still no jail for the WebDAV and VPN logins and the DNS services.
    Open: read the order of the other services. Done when the full build
    shows fail2ban running with every jail and the order is read.
- [x] Decision: a `2.x` maintenance branch (owner, 2026-12-20): it is created
  only after 3.x is released, from the tag of the last 2.x release; nothing is
  done before that. The follow-up is the issue
  [#77](https://github.com/suhancz/ansible-mailserver/issues/77). Still open
  on `feature/kolab`.
- [ ] Remove `TODO.md` and `todo/` before the pull request and squash to one commit.
- [ ] Merge into `main` and publish 2.8.0 with `release.yml`. The agent may not push to `main`; the owner merges.
- [ ] Bring `feature/kolab` up to date with the released `main`, and let its upgrade baseline deploy the released 2.8 as the old version (see `todo/upgrade-test.md` there).
