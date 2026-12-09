# fail2ban: jails for the services that face the Internet

Category file of [TODO.md](../TODO.md). Marks as in the index: `[x]` done and verified; `[ ]` to do; `[ ] in progress:` success not verified. An item closes only on CI or server proof.

State in progress, done 0, in progress 3, to do 3 (added 2026-12-09, not counted in the index).

## Decisions of the owner

- 2026-12-09: the VPN clients stay ignored by fail2ban
- 2026-12-09: every externally facing service has its fail2ban jails
- 2026-12-09: once the log paths are confirmed, the fail2ban test workflow really tests fail2ban, with the services attacked from several external IP addresses, and a successful login on each service comes before the lockouts

## Items

- [ ] in progress: the VPN pools (`wireguard.ipv4_pool`, `wireguard.ipv6_pool`) are in `ignoreip` of `tasks/security/fail2ban.yml` (038b7f6). Pushed, not run; nothing shows that a failed login from a pool address is not banned.
- [ ] in progress: the `roundcube-auth` jail with the log `/var/log/roundcubemail/errors.log` and a task that creates the file (038b7f6). The path comes from a Kolab troubleshooting guide, not from the server or a CI log; the owner of the file (`apache`) is not confirmed either. fail2ban refuses to start when a jail has no log file.
- [ ] in progress: `tests/fail2ban_samples.sh` and its step in `.github/workflows/tests-container.yml` make failed logins against IMAP, POP3, SMTP, FTP, SSH, the Roundcube login and the basic-auth paths of Apache, and print the log lines and the `fail2ban-regex` results (a33cea7). Not run. The container job is not blocking and may not get far enough for the services to run.
- [ ] confirm the log paths and the log lines from the CI run (`##### fail2ban-sample:` lines in `test-container.json` on `ci-results`): Roundcube, guam, iRony, ActiveSync, Apache, the mail log or the journal (a container without rsyslog has no `/var/log/maillog`), vsftpd, sshd.
- [ ] write filters and jails from those lines for the services that have none: the IMAP and POP3 front end (guam; Cyrus sees only `127.0.0.1` behind it), ActiveSync, iRony, WebDAV, PowerAdmin, DynDNS. DNS and WireGuard log no failed logins. Which of them face the Internet is not checked against the firewall tasks.
- [ ] after the log paths are confirmed (owner, 2026-12-09): change the fail2ban test workflow to really test fail2ban. Before any lockout, log in successfully on every service from every external address with a valid test account: this shows that each service accepts a login, that the account works, and that a successful login is not counted as a failure. Then attack every service from several external addresses: public ranges such as the documentation ranges 192.0.2.0/24, 198.51.100.0/24 and 203.0.113.0/24, added to the loopback of the container, never loopback, LAN or VPN pool addresses (those are ignored or treated as internal). Check for each service: every attacking address is counted and banned by the right jail after `maxretry`, the ban is in the firewall, an address that stays below `maxretry` is not banned, a banned address is refused even with the correct password while an unbanned address still logs in, and an address in a VPN pool is never banned. Open: whether the container can apply bans (the ban action needs firewalld or iptables inside the container), the `findtime`, `maxretry` and `bantime` values of the test, and which valid test account each service can use.
