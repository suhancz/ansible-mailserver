# Release 2.8.0

[Index](../TODO.md)

Owner rules: pushes to `feature/*` only, never to `main`; no merge into `main` and no release until every item is solved; `VERSION` is raised only after the full build passes.

- [x] The variables `acme_directory`, `lego_ca_certificates` and `lego_ca_server_name` (c2e33b852, in the readme). The full build of `8ab649272` (run 50541466983) got a certificate from Pebble with them: `##### certificate: ok`.
- [x] The package lists `files/dnf/*.txt` and `files/python/requirements-controller.txt` (b32eddb40, 4c6374f74). The role ran through in the same run (ok=1049, failed=0), so every package of them installed.
- [x] Reality check, first part (2026-12-18). Done:
      `docs/container.md` was referenced by the `Dockerfile` and the converge
      script but did not exist, so it is written; the readme links it and this
      index; `LEGO_CA_CERTIFICATES` and `LEGO_CA_SERVER_NAME` are removed from
      `PassEnvironment` of `mailserver-converge.service` (nothing read them:
      `tasks/ssl.yml` sets them from the role variables, which the extra vars
      already give). Done 2026-12-20: the log of the full build of `e0b39d2c9` (run 50621198163) confirms the ports 25, 587, 993, 465, 143, 110, 995, 80, 443,
      21, 53, 53/udp and 25472/udp, the volume `/var/lib/mailserver-state`
      (`volume mailserver-state: ok`, `secrets.yml: ok`) and that `/config` is
      unmounted after the converge (`config unmounted: ok`).
- [ ] in progress: reality check, second part (everything below is read and
      changed; no full build or CI run covers it yet): read every task, default, var, file and template of the role for unused files and variables. Delete one only when its exact functionality is confirmed elsewhere; otherwise record it here.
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
      Done 2026-12-25 (owner's value): `min_ansible_version` is "2.16" now; "2.9" was far below what the role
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
      key and the server has no pre-shared key. `mailserver_auto_restored`
      (`tasks/restore.yml`) is read by the same file and by three tests, so it
      stays.
      Lint (2026-12-20, `ansible-lint` of the connector, not the CI config):
      `tasks/`, `handlers/` and `defaults/main.yml` are clean at the
      `production` profile (0 failures, 0 warnings; 2026-12-20, `393db0738` and
      later). Done: `yes` and `no` are `true` and `false`; the long lines have a
      `yamllint disable-line` comment; the two `no-handler` tasks (systemd
      reload, IPv6 reboot) have a `noqa` with the reason; `aide -u` has a
      `changed_when`. Every use of `public_dns`, `reset`, `production`,
      `forgotten_mariadb_root_password` and `mailserver_container` has the `bool`
      filter, also the flags of the backup unit template and the `comment` flag of
      the config line lists; `tests/test_boolean_switches.py` keeps it so. The CI
      lint (super-linter, `VALIDATE_ALL_CODEBASE: false`) checks changed files
      only and was not read for these commits.
- [x] The full build passes on `feature/release-2.8`: runs 50579565710 and
      50579569422 on `14308d48f` (2026-12-20, about 17 minutes each) are green,
      the head commit at that time; the job result is the proof, the log was not
      read. History: green on
      `8ab649272`
      ([run 50541466983](https://github.com/suhancz/ansible-mailserver/actions/runs/50541466983),
      no failed tasks, 2026-12-19 21:57 UTC); red on later commits: runs
      50556615300 (`86ceb5057`) and 50563926772 (`c23c751c1`) failed on fail2ban
      and on the WireGuard port. Runs 50570971964 and 50570976793 (`b2cbfa7`)
      are red too: the WireGuard port and the deploy are fine there, and the only
      failed unit is `fail2ban.service` (the postfixadmin filter without `<HOST>`,
      fixed in `992df375f`; see the fail2ban item below). The first runs on
      `992df375f` (50579183168, 50579187927) were replaced by the runs of
      `14308d48f`, which are green. Closed on those.
- [x] Raise `VERSION` to 2.8.0, only after the full build passes: done after run 50541466983; `main` is not touched, so nothing is released.
- [ ] in progress: write the plain-language changelog of every change of 2.8 (owner rule); changelog fragments are cleaned up on the merge. A draft is in `CHANGELOG.md`: its entries come from commit messages, these notes and the file list, not from the diffs; the owner reviews it and the entries marked (to check) need a look at the code. The entry on the
      boolean switches (2026-12-20) is written from the diffs.
- [ ] in progress: check before release readiness (owner rule): the start order of every service and the fail2ban jails of every service. Read on 2026-12-19 (`tasks/fail2ban.yml`, `tests/test_service_order.py`), no code changed:
  - Jails on: sshd, selinux-ssh, the apache jails (auth, badbots, noscript, overflows, nohome, botsearch, fakegooglebot, modsecurity, shellshock), php-url-fopen, horde, postfix, postfix-rbl, sendmail-auth, sendmail-reject, dovecot, sieve, postfix-sasl, mysqld-auth, pam-generic.
  - Off in the file, as comments: vsftpd, mongodb-auth, slapd and the custom postfixadmin jail. The role installs and runs vsftpd (`tasks/ftp.yml`), so FTP logins have no jail. The postfixadmin filter is copied but its jail is off.
  - No jail at all for the WebDAV and VPN logins (PAM through httpd) or for the DNS services.
  - Start order: two groups are pinned by `tests/test_service_order.py`: the FTP passive rules (handler after vsftpd, unit After=, PartOf= vsftpd) and the DNS drop-ins `dnsdist-after-dns.conf` and `pdns-recursor-after-pdns.conf` (After= and Wants=, not Requires=). The other services are not read.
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
  - Full build 50563926772 (`c23c751c1`): `fail2ban-client -t` passes and
    the log files of the two new jails exist, but `fail2ban.service` prints
    "Server ready" and exits with status 255; the cause is not known.
    `5bd2b5052` adds the end of `/var/log/fail2ban.log` and the log files of
    the stock jails to the diagnose output; no run has read it. The same run
    failed on the WireGuard port (fixed: 25472, `5bd2b5052`).
  - Full build 50570971964 (`b2cbfa7`), read from the diagnose output: the
    journal of fail2ban says "Server ready" and "Main process exited,
    code=exited, status=255"; `fail2ban-client -t` passes; `/var/log/fail2ban.log`
    has `ERROR No failure-id group in 'PostfixAdmin (user|admin) login failed
...'` while the jail `postfixadmin` is created, then "Shutdown in
    progress" and every jail stops. Cause: `files/fail2ban/postfixadmin.conf`
    had the address as a hand-written IPv4 pattern without a group. Fixed in
    `992df375f` (`<HOST>`) with `tests/test_fail2ban_filters.py`, which failed
    on the old filter and passes now; the same test is on `feature/kolab`
    (`64dc0c1d2`). The full build of `14308d48f` (runs 50579565710 and 50579569422) is green, and `fail2ban` is one of its checked services; the
    log of those runs was not read, so "every jail runs" is not read directly.
    Read on 2026-12-20 (`tasks/fail2ban.yml`, `tasks/main.yml`,
    `tasks/dropins.yml`, every After=, Requires=, Wants= and PartOf= line of
    the repository), no code changed: 28 jails are on; `slapd` and
    `mongodb-auth` are off because nothing sets a log file for them. Not
    checked: the log file of the postfixadmin jail (said to be made in
    `postfixadmin.yml`) and the log files of the stock jails
    `apache-modsecurity`, `sendmail-auth`, `sendmail-reject` and
    `postfix-rbl` on the image; only the custom filter has a test.
    Order set by the role: the FTP passive rules (After and PartOf vsftpd,
    tested); the DNS drop-ins (pdns, then the recursor, then DNSDist, only
    with `public_dns`, installed before the first DNS service starts; tested
    since 2026-12-20 by `DnsOrderTest` in `tests/test_service_order.py`, four
    tests); `certificate-renewal.service` (waits for pdns, the
    recursor and DNSDist); each backup unit (After and Requires its service).
    All other services (MariaDB, LDAP, Postfix, Dovecot, Apache, Horde,
    SpamAssassin, antivirus, Redis, WireGuard) rely on the units of the
    distribution; the role adds no order between them and those units were
    not read. `fail2ban` is configured last and has no After= on the services
    whose logs it reads; its log files exist by then.
    Changed 2026-12-20 (536e84aec, `tasks/fail2ban.yml`): the Apache jails
    read `%(apache_error_log)s`, which is `/var/log/httpd/*error_log` on EL
    and does not match the logs of the vhosts (`webdav_error.log`,
    `vpn_error.log`, `postfixadmin_error.log`, `poweradmin_error.log`,
    `wildcard_error.log`). The jail file now sets
    `apache_error_log = /var/log/httpd/*error*log` in `[DEFAULT]`. A failed
    WebDAV or VPN login (`mod_authnz_pam`) logs `AH01617 ... Password
Mismatch`, which the stock `apache-auth` filter matches, so the `apache-auth`
    jail covers these logins and no new jail is needed. Not checked: the EL
    default path on the image (read from the fail2ban sources, not from the
    container), and no lint, unit test or full build has run on the change;
    `fail2ban-client get apache-auth logpath` in a full build would show it.
    Decided by the owner and done 2026-12-20: `pdns` (gmysql, connects at
    start), `postfix` (MySQL maps) and `dovecot` (SQL auth) start after
    `mariadb.service`: `tasks/mariadb_dropins.yml` installs
    `after-mariadb.conf` (After= and Wants=, not Requires=, so a restart of
    MariaDB does not restart them) and `tasks/main.yml` imports it right after
    `mariadb.yml`; `MariadbOrderTest` in `tests/test_service_order.py` pins it.
    The unit tests (100) and `ansible-lint` of `tasks/` pass; no full build
    has run on it. Left out on purpose: Horde and PostfixAdmin (Apache and
    php-fpm connect per request). Open: the LDAP server (`dirsrv@`) has no
    order either, and nothing in `templates/` or `files/` was found that
    reads it, so its users are not known. The WebDAV and VPN jail question is
    answered by the log-path change above, once a full build confirms it. Done when the full build log shows fail2ban running with
    every jail (the DNS drop-ins have their test now), and the owner has
    decided the two points.
- [x] Decision: a `2.x` maintenance branch (owner, 2026-12-20): it is created
      only after 3.x is released, from the tag of the last 2.x release; nothing is
      done before that. The follow-up is the issue
      [#77](https://github.com/suhancz/ansible-mailserver/issues/77). Still open
      on `feature/kolab`.
- [ ] Remove `TODO.md` and `todo/` before the pull request and squash to one commit.
- [ ] Merge into `main` and publish 2.8.0 with `release.yml`. The agent may not push to `main`; the owner merges.
- [ ] Bring `feature/kolab` up to date with the released `main`, and let its upgrade baseline deploy the released 2.8 as the old version (see `todo/upgrade-test.md` there).
