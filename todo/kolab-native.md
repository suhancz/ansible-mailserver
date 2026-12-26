# Kolab-native: use Kolab features instead of custom code

[Index](../TODO.md)

Top priority (owner, 2026-12-01): wherever the role has custom code and Kolab has a native equivalent, use the native one. Source of the first findings: the Kolab documentation read on 2026-12-01 (mostly the Kolab 4.0 documentation); the role installs Kolab 16, so every finding below is unverified for Kolab 16 until checked on a Kolab 16 server or its documentation.

First findings, not proven:

- native in Kolab 16: the Kolab SMTP Access Policy (Postfix policy services `recipient_policy`, `sender_policy`, `submission_policy`): the envelope sender must match the authenticated user, delegation, per-user send and receive restrictions; no global blacklist or whitelist
- native in Kolab: Amavis for spam, virus and DKIM signing and verification (the role runs `opendkim` and `opendmarc` as milters instead)
- native only in Kolab 4: greylisting in the Kolab API with an automatic whitelist, and rate limiting; on Kolab 16 the guides install Postgrey by hand
- no native equivalent found: HELO checks and the `helo_access` whitelist, DNSBL and DNSWL checks with the `rbl_override` map, the SPF policy daemon
- risk, addressed in the code (read 2026-12-15, not run): `tasks/mail/postfix.yml` sets `smtpd_recipient_restrictions`, `smtpd_sender_restrictions` and `submission_sender_restrictions` with the Kolab policy services (`recipient_policy_incoming`, `sender_policy_incoming`, `submission_policy`) in the lists, and `content_filter` to the Kolab value `smtp-amavis:[127.0.0.1]:10024`; still unchecked against a fresh Kolab 16 `main.cf` (see the first item below)

## Inventory of custom code (first pass, 2026-12-01)

Read whole: `tasks/kolab/main.yml`, `tasks/mail/dkim.yml`, `tasks/mail/spamassassin.yml`, and earlier `tasks/mail/postfix.yml`. Only listed by filename, not read: the other directories under `tasks/`, `templates/` and `files/`; their rows are guesses from names and sizes. The native candidates come from the Kolab documentation and are not checked on Kolab 16.

Custom code with a possible native equivalent:

- `tasks/mail/postfix.yml`, sender restrictions: replaced as a whole; candidate: the Kolab SMTP Access Policy; confidence medium
- `tasks/mail/dkim.yml` and `dmarc.yml`: OpenDKIM and OpenDMARC milters with their own key, key table, signing table and trusted hosts files; candidate: Amavis DKIM; medium for DKIM, no candidate found for DMARC
- `tasks/mail/spamassassin.yml`: a standalone `spamd`, `spamass-milter`, Razor registration and `SpamToJunk.sieve` with Dovecot-era paths; candidate: Amavis with SpamAssassin; medium; the role may run two spam checkers in parallel (unchecked)
- `templates/amavisd/amavisd.conf.j2`: renders a whole Amavis config; candidate: the Amavis setup of Kolab itself, not compared; risk: it overwrites the Kolab integration
- `tasks/kolab/main.yml`, copies of the Postfix LDAP maps as `_3.cf` files and the `main.cf` map patch (`transport_maps`, `virtual_alias_maps`, `local_recipient_maps`): a multi-domain workaround; no candidate found; confidence low
- `tasks/kolab/main.yml`, the former KolabScripts clone (`initRoundcubePlugins.sh`, `initMailForward.sh`, `initMailCatchall.sh`): replaced by module tasks, the clone is removed. The Roundcube `advanced_search` plugin is a Git checkout of its branch stable (the newest commit, from 2014), and the forward and catchall Postfix tables are made by `copy` and `lineinfile`. Not run on a host; an `/usr/src/KolabScripts` of an earlier run stays on the host
- `tasks/kolab/main.yml`, edits of shipped Roundcube files (`labels.inc`, `kolab_auth.inc.php`, `config.inc.php`): patches of package files; candidate: the Roundcube config files of Kolab; confidence low; the `labels.inc` pattern bug is known
- `tasks/kolab/main.yml`, the domain entry set with `ldap_attrs`: the code comment says the Kolab API for domains is not documented; candidate: the Kolab API; confidence low
- `tasks/misc/generate_addresses.yml`, `normalize_users.yml` and `tasks/kolab/build_ldap_aliases.yml`: the address and username scheme of the owner; the Kolab recipient policy (`policy_uid`, `primary_mail`) is already used but covers only the primary address; partly native

No native equivalent found, stays custom: the Postfix HELO checks and `helo_access`, the RBL and DNSWL checks with `rbl_override`, the SPF policy daemon, Postgrey on Kolab 16.

Outside the scope of Kolab, stays: DNS (PowerDNS, dnsdist, DynDNS, PowerAdmin), WireGuard, FTP, fail2ban, AIDE, antivirus, firewall, SSL certificates, MariaDB, OS packages, SSSD and authselect, backups, `imapsync`, and the Apache hardening in `tasks/kolab/main.yml`.

Likely leftovers, unchecked:

- `tasks/mail/postfix.yml` still creates the `vmail` user and group and `/var/vmail`, which are Dovecot-era; Cyrus keeps its data elsewhere
- the directory `templates/dovecot` held only `report-spam.sieve.j2`, which no task used; deleted on 2026-12-18 by owner request (what it did is recorded in [decisions and findings](../TODO-decisions-and-findings.md))
- `tasks/misc/elasticsearch.yml` no longer exists (read 2026-12-15); `mongodb.yml` and `redis.yml` are imported by `tasks/main.yml` (tags `mongodb` and `redis`); their purpose is not read: Amavis keeps its data in Redis (comment in `tasks/main.yml`), and `files/systemd/manticore-mongod.conf` is used by `tasks/kolab/options.yml`

First candidates to check: the sender restrictions, the DKIM and spam milters, and the whole-file Amavis template, because all three may overwrite what Kolab sets up itself.

## Items

- [ ] in progress: inventory: list every custom task, template, map and script of the role, and name for each the Kolab-native equivalent, or write that none was found, with the source (Kolab 16 documentation, a Kolab 16 server or its packages); first pass written on 2026-12-01 (see above); not read yet: `tasks/ldap/`, `tasks/httpd/`, `tasks/dns/`, `tasks/wireguard/`, `tasks/security/`, `tasks/os/`, `tasks/mariadb/`, `tasks/backups/`, `tasks/systemd/`, the rest of `tasks/misc/`, `tasks/mail/imapsync.yml`, `dmarc.yml`, and the templates and files directories
- [ ] read `postconf -n` and `master.cf` of a fresh Kolab 16 install before the role's Postfix tasks run; compare with what `tasks/mail/postfix.yml` and `tasks/kolab/main.yml` set; decide whether the restrictions of the role keep or drop the Kolab policy services (see the order item in the [index](../TODO.md))
- [ ] sender ownership and delegation: use the Kolab SMTP Access Policy instead of custom sender restrictions or sender login maps; this covers the open item to let a user send from every own address in [addresses](addresses.md)
- [ ] DKIM and DMARC: check whether the Amavis DKIM handling of Kolab replaces the `opendkim` and `opendmarc` milters of the role (`tasks/mail/dkim.yml`, `dmarc.yml`); decide before the DKIM and DMARC items for Cyrus in [role](role.md)
- [ ] greylisting: decide between Postgrey (Kolab 16) and the native greylisting of Kolab 4, together with the Kolab version of the role
- [ ] for every replacement: a CI test in the same commit (see [tests](tests.md)), then delete the custom code; HELO checks, RBL and DNSWL and SPF stay custom until a native equivalent is found
