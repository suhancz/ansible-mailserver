# Kolab-native: use Kolab features instead of custom code

[Index](../TODO.md)

Top priority (owner, 2026-12-01): wherever the role has custom code and Kolab has a native equivalent, use the native one. Source of the first findings: the Kolab documentation read on 2026-12-01 (mostly the Kolab 4.0 documentation); the role installs Kolab 16, so every finding below is unverified for Kolab 16 until checked on a Kolab 16 server or its documentation.

First findings, not proven:

- native in Kolab 16: the Kolab SMTP Access Policy (Postfix policy services `recipient_policy`, `sender_policy`, `submission_policy`): the envelope sender must match the authenticated user, delegation, per-user send and receive restrictions; no global blacklist or whitelist
- native in Kolab: Amavis for spam, virus and DKIM signing and verification (the role runs `opendkim` and `opendmarc` as milters instead)
- native only in Kolab 4: greylisting in the Kolab API with an automatic whitelist, and rate limiting; on Kolab 16 the guides install Postgrey by hand
- no native equivalent found: HELO checks and the `helo_access` whitelist, DNSBL and DNSWL checks with the `rbl_override` map, the SPF policy daemon
- risk: `tasks/mail/postfix.yml` replaces `smtpd_sender_restrictions` and `smtpd_recipient_restrictions` completely, and its values do not contain the Kolab policy services; if Kolab 16 sets them in `main.cf`, the role switches them off

- [ ] inventory: list every custom task, template, map and script of the role, and name for each the Kolab-native equivalent, or write that none was found, with the source (Kolab 16 documentation, a Kolab 16 server or its packages)
- [ ] read `postconf -n` and `master.cf` of a fresh Kolab 16 install before the role's Postfix tasks run; compare with what `tasks/mail/postfix.yml` and `tasks/kolab/main.yml` set; decide whether the restrictions of the role keep or drop the Kolab policy services (see the order item in the [index](../TODO.md))
- [ ] sender ownership and delegation: use the Kolab SMTP Access Policy instead of custom sender restrictions or sender login maps; this covers the open item to let a user send from every own address in [addresses](addresses.md)
- [ ] DKIM and DMARC: check whether the Amavis DKIM handling of Kolab replaces the `opendkim` and `opendmarc` milters of the role (`tasks/mail/dkim.yml`, `dmarc.yml`); decide before the DKIM and DMARC items for Cyrus in [role](role.md)
- [ ] greylisting: decide between Postgrey (Kolab 16) and the native greylisting of Kolab 4, together with the Kolab version of the role
- [ ] for every replacement: a CI test in the same commit (see [tests](tests.md)), then delete the custom code; HELO checks, RBL and DNSWL and SPF stay custom until a native equivalent is found
