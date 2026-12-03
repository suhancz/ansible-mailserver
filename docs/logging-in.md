# Logging in to the server

This page says which username, address and server to use for every service.
The values come from the configuration of the role. The full deployment test on a Kolab 16 machine has not run yet, so every entry marked "check" is not verified.

The examples use the user `alice`, the main domain `example.org` (`mailserver_domain`) and the custom domain `example.net`.

## Which name to use

Every user has three kinds of names:

| Name            | Example             | Where it comes from                                         | Use it for                                                                 |
| --------------- | ------------------- | ----------------------------------------------------------- | -------------------------------------------------------------------------- |
| Username (uid)  | `alice`             | `name` of the user, see [Usernames](../README.md#usernames) | WebDAV files, SSH and other system logins, the Apache login of PowerAdmin  |
| Primary address | `alice@example.org` | the username plus `mailserver_domain`                       | Webmail, calendar, address book, IMAP, SMTP, ActiveSync                    |
| Alias           | `alice@example.net` | `aliases` and `mail_domains`                                | Receiving mail                                                             |

There is one password per user (the `password` of the user). It is the same for the web interface, IMAP, SMTP, WebDAV and the system login.

The rules:

- For every mail and groupware program, the username is the full primary address (`alice@example.org`), not `alice` and not an alias.
- An alias only delivers mail to the same mailbox. Logging in with an alias or sending from an alias is not tested yet (check).
- The variable `primary_address` is not written to LDAP yet: the mailbox address is always `name@mailserver_domain`.
- A user created in the Kolab web admin gets the address from the Kolab policy `primary_mail`: `givenname@domain` in family mode, otherwise `givenname.surname@domain`. That address is the login of this user.
- The files and system services (WebDAV, SSH) use the username without the domain.

## Settings per service

| Service                                         | Address                                                  | Username               | Notes                                                                                                                                                                                       |
| ----------------------------------------------- | -------------------------------------------------------- | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Webmail, calendar and address book (Roundcube)  | `https://kolab.example.org/`                             | `alice@example.org`    | Calendar and address book are parts of the webmail. Every custom domain has its own hostname, for example `https://kolab.example.net/`; the login stays `alice@example.org`                 |
| CalDAV and CardDAV (phones, Thunderbird, DAVx5) | `https://kolab.example.org/iRony/`                       | `alice@example.org`    | The path is the one of the Kolab documentation (check)                                                                                                                                      |
| ActiveSync                                      | server `kolab.example.org`                               | `alice@example.org`    | The web server answers `/Microsoft-Server-ActiveSync` and the autodiscover paths                                                                                                            |
| IMAP                                            | `mail.example.org`, port 993, SSL/TLS                    | `alice@example.org`    | Cyrus IMAP (check the port in the firewall)                                                                                                                                                 |
| SMTP submission                                 | `mail.example.org`, port 465 (SSL/TLS) or 587 (STARTTLS) | `alice@example.org`    | A login is required and the sender has to be your own address. Port 25 is only for other mail servers                                                                                       |
| Kolab web admin                                 | `https://kolab.example.org/kolab-webadmin`               | `cn=Directory Manager` | The password is the one of the administrator user (`mailserver_admin_user`) (check the path)                                                                                                |
| WebDAV files                                    | `https://webdav.example.org/`                            | `alice`                | LDAP login (the uid), not the address                                                                                                                                                       |
| PowerAdmin (only with `public_dns: "yes"`)      | `https://poweradmin.example.org/`                        | `alice`, then `admin`  | Apache asks for the LDAP login of a member of the group Directory Administrators first, and only from the VPN. PowerAdmin then asks for `admin` with the password of the administrator user |
| System login (SSH, sudo)                        | the server                                               | `alice`                | The account comes from LDAP through SSSD                                                                                                                                                    |

The hostnames `mail`, `smtp` and `kolab` have to exist in DNS. With `public_dns: "yes"` the role creates them, otherwise you create them yourself.
The certificate covers `mailserver_domain`, the custom domains and their wildcards.

## The administrator

The user `mailserver_admin_user` is also the administrator of the services:

- its password is the password of the LDAP user `cn=Directory Manager`, which logs in to the Kolab web admin;
- its password is also the password of the PowerAdmin user `admin`;
- the role prints a warning to change these passwords before the server goes live.

## Test a login

From another machine (replace the password prompt answers):

    curl --ssl-reqd -u 'alice@example.org' imaps://mail.example.org/
    swaks --server mail.example.org --port 587 --tls --auth LOGIN --auth-user 'alice@example.org' --from alice@example.org --to alice@example.org

On the server, `testsaslauthd` checks the login that Postfix and Cyrus use:

    testsaslauthd -u alice@example.org -p 'PASSWORD'
    testsaslauthd -u alice -r example.org -p 'PASSWORD'

If the address works in the webmail but not in IMAP or SMTP, the username has to be the full primary address in the mail program, not the short username.
