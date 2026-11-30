# Backups and restores, explained simply

Think of the mail server as a house full of rooms: the mail room, the address
book, the key cabinet, the FTP shelf and so on. A backup is a photo of a room.
A restore is putting the things in the photo back where they were.

This page explains what the role does with those photos, in plain words.

## 1. What gets photographed

Eleven things are backed up:

| Room | What is in the photo |
|---|---|
| mariadb | The databases (a full copy of the data directory) |
| ldap | The LDAP address book (the Directory Server backup) |
| postfix | Postfix settings and the stored mail in `/var/vmail` |
| dovecot | Dovecot settings |
| opendkim | The DKIM signing keys and settings |
| opendmarc | The DMARC settings |
| ssl | The Let's Encrypt certificates |
| pdns | The PowerDNS settings |
| wg_vpn | The WireGuard (VPN) keys and settings |
| horde | The Horde webmail settings |
| vsftpd | The FTP settings and the files of the users |

## 2. Every day, on its own

Each room has a small alarm clock (a systemd timer). Once a day it takes a
new photo and puts it in `/backup/<room>/`. Photos older than 7 days are
thrown away so the disk does not fill up. If the server was off at the
usual time, the photo is taken when it wakes up again.

The `/backup` folder is also shown in the WebDav folder `.backup`, so you can
fetch the photos from there.

## 3. When you run the role

The role is about to rearrange the house. It does this in order:

1. **Look.** For every room it checks whether the room already exists on the
   server. A brand new server has none, so nothing below happens.
2. **Photograph.** Every room that exists gets a fresh photo, right now.
   If any photo fails, the role stops and **changes nothing**. No photo, no
   rearranging.
3. **Switch off.** The services of those rooms are stopped, so nobody is
   writing mail or changing data while the role works.
4. **Rearrange.** The normal deploy runs and writes the new settings.
5. **Put things back.** The *data* from the photos goes back (see below).
6. **Switch on.** Every service that was stopped is started again, whether
   something was put back or not.

Steps 1 to 3 run on every run, even if you only run some tags, so you are
never changing things without a fresh photo.

## 4. What is put back, and what is not

The role writes new settings during the deploy. If it put back the old
settings from the photo, it would undo its own work. So only the **data and
secrets** are put back:

| Room | Put back after the deploy |
|---|---|
| mariadb | Everything (the whole database) |
| ldap | Everything (the whole address book) |
| postfix | The stored mail (`/var/vmail`) |
| ssl | The certificates (`/etc/letsencrypt`) |
| opendkim | The DKIM keys |
| wg_vpn | The WireGuard server config and client files |
| vsftpd | The `files` folder of every user |
| dovecot, horde, opendmarc, pdns | Nothing, they only hold settings |

## 5. The switches

You can change the behavior with three variables:

| Variable | Default | What it does |
|---|---|---|
| `mailserver_backup_before_deploy` | `yes` | Set it to `no` to skip steps 1 to 3 completely. |
| `mailserver_restore_backups` | Follows step 2: `yes` if a photo was taken, otherwise `no` | Set it to `no` to put nothing back. The services are still started again. |
| `mailserver_restore_services` | All photographed rooms | A list of rooms to put back, for example `[postfix, ssl]`. |

## 6. Putting a photo back by hand

Give the role the path of the photo. For example, to bring back the whole
Postfix photo:

```bash
ansible-playbook site.yml -e postfix_backup_path=/backup/postfix/postfix-2026-11-30T00:00+01:00.tar.bz2
```

The variables are `mariadb_backup_path`, `ldap_backup_path`,
`opendkim_backup_path`, `opendmarc_backup_path`, `vsftpd_backup_path`,
`ssl_backup_path`, `horde_backup_path`, `dovecot_backup_path`,
`postfix_backup_path`, `pdns_backup_path` and `wg_vpn_backup_path`.

A path that you give yourself is always put back **completely**, settings
included, and not only the data. It is put back at the end of the run.

## 7. Things to know

- Putting back MariaDB or LDAP returns the database to how it was **before**
  the deploy. Anything the deploy added to the database is gone. If that is
  not what you want, leave the room out with `mailserver_restore_services`.
- A photo is only useful if you can read it. Try a restore on a test machine
  before you need it.
- Keep copies of `/backup` somewhere else too. A photo on the same disk does
  not help if the disk dies.

## 8. Where the code lives

| File | Job |
|---|---|
| `vars/backup_services.yml` | The list of rooms, their paths and what is put back |
| `templates/systemd/` | The photo-taking services and their alarm clocks |
| `tasks/backup_units.yml` | Installs those services and clocks |
| `tasks/backup_before_deploy.yml` | Steps 1 to 3 |
| `tasks/restore.yml` | Steps 5 and 6 |
| `tasks/restore_service_tarball_backup.yml` | Puts one tarball back |
| `tests/` and `.github/workflows/tests.yml` | The automatic tests |
