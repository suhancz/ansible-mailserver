# Backups: Kolab backup and restore

[Index](../TODO.md)

Backups failed on the old Horde setup (`main`) and must work on Kolab. Evidence from the server built from `main` (2026-11-27, `systemctl --failed`, journal): ten failed services (`dovecot`, `horde`, `ldap`, `opendkim`, `opendmarc`, `pdns`, `postfix`, `ssl`, `vsftpd`, `wg_vpn`); `mariadb` was fine. Causes: `/backup/ssl`, `/backup/ldap`, `/backup/vsftpd` (probably all) did not exist, so `tar` (GNU 1.30, `bzip2` installed) could not open its archive; the LDAP service used instance `mrak.suhan`, the instance is `slapd-mrak` (`dirsrv@mrak`); the postfix service hit the 90 s start timeout of a forking service archiving `/var/vmail`. Done = proven by CI (templates or dummy-service test); in progress = needs a real server or a test not run yet. Full verification (MariaDB, LDAP, mailbox restore) comes after the full deployment. Fixes for what only `main` has (Dovecot and Horde services, `tasks/backups.yml`, its LDAP template) are in #66, not in this branch.

Owner items of 2026-11-30 (corrected the same day), in this order:

- [ ] very first, on the current `main` (2.6.3, #66 merged): confirm that backup and restore work for everything they are meant to cover, through Ansible, and add test cases for them in the OS containers the owner prefers (the CI tests use AlmaLinux 8 today); `main` gets this as release 2.7.0 (owner, 2026-11-30: the second part of the version number is raised, the second subversion flip); then merge the relevant parts (fixes and tests) into `feature/kolab` and check them here too
- [ ] the backups made the Horde and Dovecot way (`main`) must be either compatible with the Kolab and Cyrus restore mechanisms, or come with the tools to convert them and restore them to the new system; checked on this branch as well

Owner note (2026-11-30): `tasks/mariadb/fill_mariadb_data.yml` stays in the role even when no task calls it after the PostfixAdmin removal, because it may still be useful for the backup restore (it renders `mariadb/<db>.sql.j2` and imports it into a database as that database's user). Whether the restore should use it is not decided and not an item yet.

Owner items of 2026-12-15 (usable backups come first; the 2.x to 3.x migration in [migration](migration.md) is a one-time use of them):

- [ ] Every service has a working backup, a working restore and, where data moves between versions, a migration path: IMAP mail, calendars, tasks, contacts and notes (Cyrus data and the Kolab database in MariaDB), LDAP, MariaDB, Postfix, OpenDKIM, OpenDMARC, SSL, PowerDNS, WireGuard, vsftpd and the Kolab configs. Each has a CI test that restores it and checks the data, not only the archive; the open mailbox and database restore items below stay open until then.
- [ ] Backup-only, restore-only and upgrade-only runs of the role, selected by tags and not by editing the playbook. `backup_before_deploy.yml` and `restore.yml` are tagged `always` today, so every run (also `--tags dns`) takes services offline and may restore; they must run only for their own tags or for a full deploy.
- [ ] Tags per operation (`backup`, `restore`, `upgrade`) and per component (`backup_imap`, `backup_calendar`, `backup_contacts`, `backup_tasks`, `backup_ldap`, `backup_mariadb`, and one per service of the backup list), so that `--tags backup,imap` or `--tags restore,ldap` touches only that component; the restore of one component must not stop or restore the others.
- [ ] Tests for the tag runs: a backup-only run changes no configuration and leaves the services running; a restore-only run needs only the `*_backup_path` variables; an unrelated tag run (for example `dns`) neither backs up, stops nor restores anything; `tests/main_order.yml` and `test_task_tags.py` cover the new tags.
- [ ] Document the tag runs and the restore variables in the readme and `docs/backups.md`.

Older items:

- [x] each service creates its directory (`ExecStartPre=/usr/bin/mkdir -p /backup/<name>`); test starts without directories; passed on bd51374
- [ ] in progress: LDAP backup and restore use `mailserver_hostname` as instance (as the role does elsewhere), dependency names unquoted; templates test checks the unit, the real instance on Kolab is unchecked
- [x] `Type=oneshot`, no `RemainAfterExit`: no start timeout, daily timer can rerun; test runs every service twice; real `/var/vmail` size untested
- [x] retention after the new backup, `-mindepth 1`, `-exec ... +` (escaped semicolon made systemd warn); test plants an old archive; passed on bd51374
- [x] timers wanted by `timers.target` (templates test)
- [ ] in progress: MariaDB password moved from the unit to `/etc/mariabackup.cnf` (`u=rw,go=`, `no_log` task); unit checked, writing task untested, restore (`--prepare`, `--copy-back`) must be shown to need no password. `main` still has it on the command line (#66 kept small)
- [x] tarball uses `--ignore-failed-read` (unmatched patterns no longer fail); test runs it (Kolab paths are sample files)
- [ ] in progress: Kolab equivalent of the Horde backup: `kolab` backup of `/etc/kolab`, `/etc/roundcubemail`, `/etc/iRony`, `/etc/kolab-freebusy`, restored without stopping a service; works with samples; not checked on Kolab that the four are right and complete (web admin, Syncroton config may be missing)
- [ ] in progress: Kolab equivalent of the Dovecot config backup: `cyrus-imap` backs up `/etc/imapd.conf`, `/etc/cyrus.conf`, `/etc/imap`, `/etc/cyrus-imap`; unit `cyrus-imapd.service` (`unit` field, also for restore); paths unchecked on Kolab
- [ ] in progress: Kolab equivalent of the Dovecot mail backup: `cyrus-imap-data` backs up `/var/lib/imap` and `/var/spool/imap` after a best-effort mailbox list dump (`ctl_mboxlist -d` to `/var/lib/imap/mailboxes.dump.json` as `cyrus`; failure does not fail the backup); restore variable `cyrus_imap_data_backup_path`, stops and starts `cyrus-imapd`; the dump never ran
- [ ] in progress: Kolab data in MariaDB (Roundcube, Kolab, Syncroton) covered by the MariaDB backup, directory data by the LDAP backup; nothing shows the backups hold it
- [ ] Cyrus mail data without downtime: owner decision (2026-11-27) is a snapshot of `/var/lib/imap` and `/var/spool/imap` taken together, archive the snapshot, remove it; replaces the crash-consistent archive of a running server; not built; needs a volume or filesystem with snapshots (unchecked on the server); test a mailbox restore first
- [ ] check on a Kolab server: `/usr/lib/cyrus-imapd/ctl_mboxlist` (dump silently skipped if wrong), `/etc/iRony`, `/etc/kolab-freebusy`, user `cyrus`
- [ ] `postfix` backup still archives `/var/vmail` (Dovecot Maildirs); keep while the migration reads them, then remove
- [x] restore tasks for Cyrus config and mail data run only when `cyrus_imap_backup_path` or `cyrus_imap_data_backup_path` is defined; the container test `tests/restore_after_deploy.yml` with `tests/restore_cyrus_case.yml` runs the four cases (neither path, config path only, data path only, both paths) and checks the restored files; passed in CI on f81676d (tests and lint, 2026-12-01). The test uses dummy services and sample files: it shows which archives are restored, not that a mailbox can be recovered; the mailbox restore items in this list stay open
- [ ] in progress: restore variable naming `<name>_backup_path` (hyphens to underscores): Cyrus ones renamed from `imap_backup_path`, `imap_data_backup_path` (43e8b42; breaking, unreleased; release notes); `tasks/backups/main.yml`, `README.md` updated; other uses not excluded (code search returned nothing). Both renamed variables are verified by the four-case restore test on `3b6dee1` (PR #70), using sample files and dummy services. Full-deployment verification remains open.
- [ ] after the next deploy: `systemctl --failed | grep backup`, start every backup service, read `journalctl -u <name>-backup.service`; units from `main` stay old until the role runs
- [x] CI test stage 1 (see the tests file)
- [ ] CI test stages 2 and 3, after the full deployment: MariaDB and LDAP backup and restore, Cyrus dump, mailbox restore; backups stay in progress until MariaDB, LDAP and a test mailbox restore passed in CI and on a server
- [ ] confirm the Kolab and Cyrus backups work (original list)
- [ ] in progress: separate PR for the Dovecot and Horde backups and the LDAP template on `main`: #66 merged (2.6.3, 2f56b83); not verified on a server
