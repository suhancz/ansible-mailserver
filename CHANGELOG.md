# Changelog

## 2.10.1

### Changed

- The workflow `collections-pin.yml` prints its result on every run, in the log and in the job summary: that nothing needs to change, the diff of what changed (and whether it was committed), or that nothing was changed because of an error. An error does not fail the workflow: the file stays as it is and a warning names what went wrong (Galaxy did not answer in three attempts, the pins could not be written, or the commit or push failed).
- `tests/test_galaxy_requirements.py` accepts dependencies in `collections/requirements-git.yml` that `requirements.yml` does not name (`community.library_inventory_filtering_v1` of `community.dns`, which the pin installs and whose repository has no `_v1` suffix). `tests/test_collections_pin_workflow.py` checks the three results.

### Added

- The workflow `spamassassin-lint.yml` has a job `sieve` that compiles `files/spamassassin/SpamToJunk.sieve` with `sievec` of Dovecot (package `dovecot-pigeonhole`, the compiler that `tasks/spamassassin.yml` runs) in the `:2` image, through `tests/spamassassin-lint.sh sieve`. The script also feeds `sievec` a broken script, which it must refuse. The rules of SpamAssassin stay with the job `spamassassin-rules` of `tests.yml`. `tests/test_spamassassin_lint.py` checks the job and that it names no Cyrus tool. The script takes the package from `files/dnf/base.txt`, the requirements file that the role installs from (a comment there names `sievec`).
- Packages are managed by one task, `tasks/manage_packages.yml`, as on the 3.x branch: it uses the package module and, when dnf cannot resolve the request, runs it again with `ansible.builtin.dnf` and `nobest`, so that dnf may take an older build than the best one. The handler `Show the downgraded packages` prints what that changed (`mailserver_downgraded_packages`); a second failure stops the run with its error. Every package install of `tasks/packages.yml` uses it: the EL repositories, the Remi and Raven release packages (with `manage_packages_disable_gpg_check`), the packages of the role, the PHP 7.4 packages and the UEK packages. The Docker image layer that runs the package tasks copies `tasks/manage_packages.yml` and `handlers/main.yml` too. `tests/test_manage_packages.py` checks the task, the handler, the callers and that Dockerfile copy.

## 2.10.0

### Added

- The settings of the PowerDNS authoritative server are the data structure `pdns_config` in `defaults/main.yml`, and `pdns_config_extra` is merged over it key by key, so only the settings that differ are listed (the same way as `recursor_config` and `recursor_config_extra`). The authoritative server has no YAML format: the file holds `key=value` lines. The other variables are `pdns_conf_path`, `pdns_conf_owner`, `pdns_include_dir` and `pdns_include_file`.
- The handler `Check the pdns configuration before a restart` listens to `Restart pdns` and runs `pdns_server --config=check` on the configuration directory before the restart. Handlers run in the order of `handlers/main.yml`, so a configuration with an error stops the play and the running pdns is not restarted.
- The ports of the DNS services are variables: `pdns_port` (5300, the authoritative server; `local-port` of `pdns_config`), `recursor_port` (5301, the recursor) and `pdns_api_port` (8081, the PowerDNS API). The forwarders of the recursor, the DNSDist backends, the wait tasks and handlers, the calls of the API in `tasks/propagate_dkim_txt_records.yml` and `tasks/wait_for_dns.yml` and the `PDNS_API_URL` of lego (`tasks/ssl.yml`, `templates/systemd/lego.env.j2`) use them, so a changed port is changed in one place. `pdns_config` sets `webserver-port` to `pdns_api_port`, so the file of the role has this line now (the value is the default of pdns). The ports in `tests/container_deploy.sh` and in the comments of the systemd drop-ins stay the default values.

### Changed

- The settings are written to `/etc/pdns/pdns.d/99-ansible-mailserver.conf` (`tasks/pdns.yml`, `templates/pdns/ansible-mailserver.conf.j2`) and no longer to `pdns.conf` one `lineinfile` per key, which left a backup of `pdns.conf` for every changed key. The role sets `include-dir=/etc/pdns/pdns.d` in `pdns.conf` with `community.general.ini_file` (a file without sections) and creates the directory. pdns reads `pdns.conf` first and then the files of the directory in POSIX order, and a later plain key replaces an earlier one: the name starts with `99-`, like the Apache files of the role, so that the file is read after the other numbered files. The include-dir, `pdns.conf` and the file of the role belong to `pdns:pdns`. The old lines of the role in `pdns.conf` of an existing server stay and are overridden.
- pdns is restarted by the handler `Restart pdns` when the configuration changed.
- The task `Install packages` in `tasks/packages.yml` installs `files/dnf/controller.txt` together with `files/dnf/base.txt`, so a server keeps the packages of the controller. The Docker image installed them before.
- The job `template-syntax` of `tests.yml` runs in the released image `ghcr.io/suhancz/ansible-mailserver:2` (the new input `image` of the action `container-test`; the default is still AlmaLinux 8). `tests/template_syntax_container.sh` installs the latest versions of its packages without the metadata of the repositories that no package needs, prints the output of `dnf` and the time of each install step, and adds no repository. The complete rendered file, with its `gmysql-*` settings, passes `pdns_server --config=check`. The check of the API runs on a copy of that file without the `gmysql-*` and `launch` lines, because the `gmysql` backend needs a running MariaDB, and `pdns_server` starts with a bind backend instead: 200 with the key, 401 without it, and no answer on the next port. The role still writes the `gmysql-*` settings.

### Fixed

- The task `Restart pdns` in `tasks/pdns.yml` runs only with `public_dns` and `reset`; it ran on every run before.

## 2.9.7

### Changed

- The jobs of `.github/workflows/linter.yml` live in included workflow files that `linter.yml` calls as `./.github/workflows/NAME.yml`: `file-modes.yml` (the check and the repair of the executable permissions, moved unchanged), `duplicates.yml` and `lint-report.yml` (the former `report-lint` job). The Super-Linter job stays in `linter.yml`. The called jobs have a prefix in their names, for example `File modes / Check executable permissions`; a required status check with an old name has to be renamed in the branch protection.
- The duplicates of every folder (limit 5 percent) run in their own job with their own log: `tests/split_lint_log.py` writes `duplicates.log` and `jscpd-folders.json`, the artifact is `duplicates-log`, and `lint-report.yml` publishes `lint/duplicates.log`, `lint/jscpd-folders.json` and `lint/jscpd-folders.log` on `ci-results` and appends the summary to `lint.log`. The Super-Linter job no longer runs the folder loop. The job still fails over the limit or when the check did not run.
- `.github/linters/zizmor.yml`: `linter.yml` joins the files that the `self-repository` rule ignores, because actionlint does not accept the `$/` syntax for included workflows yet.
- The release workflow merges main into `feature/release-2.x` with the message `chore: merge main (release <version>) into <branch>`, so that the merge commit follows Conventional Commits without relying on the merge-commit ignore rule of commitlint.

## 2.9.6

### Changed

- The lint job limits the duplicated code of every folder to 5 percent, not only of the whole codebase: one `jscpd` run for each folder of the tracked files and for each of its parent folders, so `a/b/c`, `a/b` and `a` each have their own limit (step "Limit the duplicates of every folder to 5 percent" in `.github/workflows/linter.yml`). The output is part of the published Super-Linter log. The check of the whole codebase stays the `jscpd` run of Super-Linter with the same config.
- One script does the NAT routing of the WireGuard server: `/etc/wireguard/helper/nat-routing.sh add` in `PostUp` and `nat-routing.sh remove` in `PostDown` of the server config replace `add-nat-routing.sh` and `remove-nat-routing.sh`. The rules and their order are the same, and any other argument ends with exit code 2 without a change. The role deletes the two old scripts; WireGuard restarts once to read the new config.
- The Apache templates in `templates/httpd/` share three include files: `ssl-certificate.inc.j2` (the five certificate lines of the HTTPS vhosts), `poweradmin-docroot.inc.j2` (the document root, logs and directories of the clientip and dyndns vhosts) and `redirect-to-https.inc.j2` (the port 80 redirect of the main, webdav and horde vhosts). The vhosts render the same directives as before, with two changes in the files: the certificate lines now stand at the top of each HTTPS vhost (Apache does not care about their position), and the redirect conditions of the main vhost are indented like those of the others. `tests/test_httpd_includes.py` also fails when a block of five lines stands twice in these templates.
- The Apache vhosts name their shared parts with the Apache `Include`, not with a Jinja `{% include %}`: the certificate lines, the PowerAdmin document root and the redirect to HTTPS of each port 80 vhost are files in `/etc/httpd/snippets` that `tasks/httpd_snippets.yml` writes before the vhosts (the paths are `httpd_ssl_certificate_file`, `httpd_poweradmin_docroot_file` and `httpd_redirect_*_file` in the defaults). The vhosts come out the same.
- New CI job `template-syntax`: the PHP, shell, Python and INI templates are rendered (`tests/render_templates.py`) and read by `php -l`, `bash -n`, `py_compile` and an INI parser; the `httpd-render` job also checks that Apache refuses a vhost whose include is missing.
- The lint job reports the duplicates of every folder: `lint.log` names the folders over the limit with their clones, `jscpd-folders.json` lists all folders (worst first), and the job fails when a folder is over the limit or the folder check did not run.
- New CI test `spamassassin-rules` (in the systemd matrix of `tests.yml`): the task `tasks/spamassassin_rules.yml` (split out of `tasks/spamassassin.yml`, the role imports it) writes the rules into the `local.cf` of the SpamAssassin package, the rules that name the users and the domains are checked, and `spamassassin --lint` reads the result.
- The SpamAssassin rules in `defaults/main.yml` take the local parts and the domains from the two variables `spamassassin_mail_users_regex` and `spamassassin_domains_regex`, written once; the lines of the three rules that built them were the same (`defaults` was over the limit of 5 percent).
- The workflows repeat less, so that `.github` and `.github/workflows` stay under the limit of 5 percent: `tests-boulder.yml` starts Boulder with the action `.github/actions/boulder` instead of its own copy of the steps (with `publish: "true"`); `full-build.yml` runs the full build, the ACME test and the PowerDNS recursor test as the three entries of one matrix job (the names of the checks are the same); the new action `.github/actions/container-test` runs a script in a container and collects its log for the four jobs of `tests.yml` that do that; the action `collect-log` has a new input `append` for the journals that are added to the log first.
- New CI job `httpd-render` in `tests.yml` ("Apache test of the rendered vhosts"): `tests/httpd_render_container.sh` renders every vhost of `templates/httpd`, the two access includes and the DoH snippet with the defaults of the role in an AlmaLinux 8 container with Apache, `mod_ssl` and `mod_authnz_pam`, and runs `httpd -t`, the command that `dyndns-sync` runs before it reloads Apache. A broken file has to fail as a control. The job is part of the report of the tests.

## 2.9.4

### Fixed

- A push to the maintenance branch `feature/release-2.x` no longer publishes a release. The workflow `release.yml` published 2.9.3 from a push to that branch, which `main` did not have. Only `main` publishes on a push now; a release from another branch is started by hand (Actions, Publish release, Run workflow). A test in `tests/test_release_workflow.py` keeps the trigger.
- The sync job of the release workflow uses the environment `automation` and, when the variable `APP_ID` is set, the token of a GitHub App (`actions/create-github-app-token`, secret `APP_PRIVATE_KEY`) to merge `main` into the maintenance branch. The App can be on the bypass list of a ruleset that blocks other pushes to the branch; the token of the workflow cannot. Without the variable the job merges with the token of the workflow, as before.
- `tasks/wireguard.yml` is formatted the way Prettier wants it (the lint job checks the files of a change). The tasks do the same as before.

### Documentation

- [docs/maintenance-branch.md](docs/maintenance-branch.md) explains the maintenance branch: how it is synced from `main`, the GitHub ruleset that protects it (including the App that the sync job needs for "Restrict updates"), and what to change after 3.0 is released to keep maintaining 2.x.

## 2.9.3

### Changed

- Who may reach the admin pages is written in one place. The role renders two Apache includes from `templates/httpd/access.inc.j2`: `httpd_access_admin_file` (`/etc/httpd/snippets/access-admin.inc`) has the VPN pools and the machines of the admin user (the file of `dyndns-sync`), `httpd_access_all_file` (`/etc/httpd/snippets/access-all.inc`) has the pools and the machines of every dyndns zone. The vhosts of PostfixAdmin and PowerAdmin include one of them inside their `RequireAny` instead of repeating the pools and the dyndns file in each block, so a new admin page or another source is a change of one template. Who gets in is the same as before: PostfixAdmin takes the VPN and the admin's machines, PowerAdmin the VPN and the machines of every zone. `dyndns-sync` is unchanged: it still writes the `Require forward-dns` files and reloads Apache after `httpd -t`, and the includes read those files with `IncludeOptional`, so a new machine needs no new include.
- The role writes the includes before Apache is restarted, in the tasks that render the vhosts (tags `wireguard`, `postfixadmin`, `dyndns` and `poweradmin`), and a vhost uses `Include`, not `IncludeOptional`, so a missing include stops the Apache test instead of opening a page.

## 2.9.2

### Fixed

- The role uses `ansible_facts` and no longer the injected fact variables (`ansible_distribution`, `ansible_default_ipv4` and the others), which current Ansible deprecates. The result is the same on a server; the deprecation warnings are gone.
- The collections that the Git fallback installs are the release tags of `collections/requirements.yml` (`collections/requirements-git.yml`). The fallback followed `main`, and `community.mysql` on `main` only redirects its modules to `ansible.mysql`, which was not installed, so `community.mysql.mysql_user` in `tasks/mariadb.yml` could not be resolved and the full build failed. `community.dns` has no tag for its version, so it uses its newest tag. A test in `tests/test_galaxy_requirements.py` rejects an entry that follows a branch, a repository that is not named like its collection, and a collection of the tasks that is missing from the file.

### Collections

- One script, `collections/install.sh` (moved from `tests/galaxy_install.sh`), installs the collections for the server install, the image, the converge script and the CI jobs. It tries Galaxy three times with 20 seconds between the tries, then installs `collections/requirements-git.yml`, and fails when that fails too. The folder is its second argument, else the first folder of `ANSIBLE_COLLECTIONS_PATH`. It does nothing when every collection of the requirements is in the folder already. With `--upgrade` it always downloads and replaces older versions.
- `install.sh` calls that script with `--upgrade` instead of its own copy of the loop, so the notes of 2.9.0 about its installation still hold: the collections go to `/usr/share/ansible/collections` and that folder is first in `ANSIBLE_COLLECTIONS_PATH`.
- The folder is set and the collections are in it before every playbook runs: the Dockerfile sets `ANSIBLE_COLLECTIONS_PATH=/usr/share/ansible/collections` and installs into it, `docker/mailserver-converge.sh` and `docker/mailserver-packages.sh` use the same folder, and the jobs of `tests.yml` that run a playbook and `tests/vpn_routing_container.sh` call the script first. `tests/test_collections_before_playbooks.py` checks the order and that no other file runs `ansible-galaxy collection install`.

### Continuous integration

- Commit messages are checked: `.commitlintrc.yml` extends `@commitlint/config-conventional` and Super-Linter runs commitlint on the commits of a pull request. `ENFORCE_COMMITLINT_CONFIGURATION_CHECK: true` fails the lint job when the configuration is missing, and the commits of the repair job of the linter start with `ci:`. A squash merge takes the title of the pull request, so that title has to be a Conventional Commit too.
- The jobs of `linter.yml` and `tests.yml` publish their logs on the `ci-results` branch also when the workflow is cancelled, as `full-build.yml` already did.

## 2.9.1

### Fixed

- The job "sync-maintenance-branch" of the release workflow can merge `main` into `feature/release-2.x` again (`.github/workflows/release.yml`). 2.9.0 made the token of the workflow read-only and gave write access only to the job that creates the release, so the sync job failed after the release was published. The job has `contents: write` now. A test in `tests/test_release_workflow.py` keeps it.

## 2.9.0

### Fixed

- A second run over a server with signed DNS zones no longer fails at "Fail if the issue is not about DNSSEC being already enabled". The current `pdnsutil` says "already secure, remove keys with 'pdnsutil zone remove-key' if needed", and the task only knew the older text with `remove-zone-key`. It looks for "already secure" now (`tasks/dns_records.yml`).

- The directory server keeps its certificate when the main certificate has an empty subject (`tasks/ldap.yml`). 389-ds of EL8 crashes on such a certificate (389ds issue 4947); a certificate with only Subject Alternative Names is valid, so the other services use it. Let's Encrypt gives a Common Name by default, Pebble does not.
- `openssh-server` is in the DNF list of the role (`files/dnf/base.txt`), so a container or a minimal machine has `sshd` and its configuration.
- The firewall rule for the FTP passive ports drops only new connections (`ct state new`) to ports 40000 to 50000 (`templates/nftables/ftp_passive.nft.j2`). It dropped every TCP packet to that range, so the reply (SYN-ACK) to an outgoing connection whose source port was in the range was lost too. Such a connection timed out when it was opened, for example a request to DoH from a LAN source in the tests. The full build of the fix passes; the cause is not proven by more than that one run. A test in `tests/test_ftp.py` keeps the rule.
- The task that installs the nftables rules of the FTP passive ports checks the file with `nft -c` before it replaces the old one, so a syntax error stops the run at that task (`tasks/ftp.yml`). The line that names the cgroup of `vsftpd.service` is left out of the check, because that cgroup exists only while vsftpd runs. The new job "Syntax of the FTP passive-port rules" (`tests/nft_ftp_passive_container.sh`) checks the whole file with a cgroup that it creates, and checks that a broken file is refused.

- The release workflow (`.github/workflows/release.yml`) as on `feature/kolab`: a manual run has no input any more (Checkov CKV_GHA_7) and publishes the `VERSION` of the selected ref; the workflow call still accepts a version. The token is read-only except in the job that creates the release.

### DNS over HTTPS

- DoH is rate limited in DNSDist: a client that sends more than `dns_over_https_rate_limit` DoH queries per second (default 10) gets the excess dropped, per IPv4 address and per IPv6 /64 (`templates/dnsdist/dnsdist.conf.j2`). Plain DNS on port 53 is not limited. `dns_over_https_rate_limit: 0` switches the limit off. Never limited: the VPN pools, the addresses of the records of the dyndns zones and the networks of `dns_over_https_unlimited_extra`.
- New script `dyndns-sync` (`/usr/local/sbin/dyndns-sync`, `templates/dyndns/dyndns-sync.sh.j2`), started by a path unit when a dyndns update arrives and once at the end of the run. It reads the dyndns zones of PowerDNS with `pdnsutil` and writes three files: the addresses of all their A and AAAA records (`dyndns_addresses_file`, read by DNSDist for the exemption) and two Apache includes with `Require forward-dns` lines (`dyndns_forward_dns_file` for the zones `dyndns.<domain>` and `<admin>.dyndns.<domain>`, `dyndns_forward_dns_all_file` for every dyndns zone). Apache is reloaded after `httpd -t` when an include changes; a failed test puts the old files back, and a failed read of PowerDNS keeps them.
- The vhosts of PowerAdmin and PostfixAdmin no longer have fixed `Require forward-dns` lines. PowerAdmin includes the file of every dyndns zone, so the users of the zones reach it from their own machines; PostfixAdmin includes only the file of the admin's zones. Without the files only the VPN pools get in.
- The template of `dyndns-sync` has no Jinja tag on a line of its own: the paths and names are quoted assignments (`list="{{ dyndns_addresses_file }}"`) and the DoH switch is the shell variable `exempt_doh`, so that shellcheck and shfmt read it as shell. It is indented with tabs, as shfmt wants.
- Checked by hand, not in the unit tests: the script ran as root with a stand-in `pdnsutil`, `httpd` and `systemctl`. It wrote the two includes and the address list (mode 0640, a bad address left out), a second run changed nothing, a failed configtest put the old include back and removed the new one, and a failed `pdnsutil` kept every file. The task that starts it ("Write the forward-dns names and the DoH sources from the dyndns zones") has `failed_when: false`, so a green deploy shows nothing; the full build of `65b012fbb7` was green without any check of the files. The full mode of `tests/container_deploy.sh` now runs `tests/dyndns_sync_check.sh` in the container after the DoH checks: the result of the first run, the header of both includes, the group and mode of the address list, and a record that it adds to the zone of a second user, which has to reach the include of every zone and the address list but not the include of the admin after a second run. The full build of `a0958723dc` ran it on a real PowerDNS and Apache and every step passed: the first and the second run of the service succeeded, both includes and the address list were written (group `dnsdist`, mode 640), the record of the user `bob` was in the include of every zone and in the address list and not in the include of the admin, and Apache ran after the reload. That also confirms the output of `pdnsutil list-zone` that the script reads, for an A record. Not exercised in CI: AAAA records, and the rollback after a failed configtest (only the hand run above).

### install.sh

- New `install.sh`: installs the role on this machine or, with `--host`, over SSH, with the variable files of a directory. The playbooks that it runs are written by the script at runtime, so the repository has no playbook next to the role.
  It installs the collections of `collections/requirements.yml` with `--upgrade` into `/usr/share/ansible/collections` and puts that directory first in `ANSIBLE_COLLECTIONS_PATH`, so that a machine with older collections in `~/.ansible/collections` uses the new ones.
  The Dockerfile and `docker/mailserver-converge.sh` are unchanged.

### Tests

- New job "Certificate from Boulder" (`.github/workflows/tests-boulder.yml`, `tests/boulder_subject.sh`). It starts Boulder, the CA software of Let's Encrypt, issues a certificate with lego and checks that the subject has a Common Name and that the names are in the Subject Alternative Names.
  Pebble, which the other ACME tests use, drops the Common Name, so a certificate from Pebble has an empty subject and the tests could not show how a real Let's Encrypt certificate behaves.
  The job does not run the role and the other ACME jobs still use Pebble. The images of Boulder are kept in the container registry of GitHub and shared by the branches.
- New job "Port 443 from the sources of the views test" (`tests/lan_source_443_container.sh`). It starts listeners on ports 443, 53 and 8443 and connects to port 443 from the default, LAN and outside test sources, so a firewall that drops TCP from one source shows in about 30 seconds and not after the 17 minutes of the full build. The recursor test runs the same probe, and unit tests cover both.
- The full build prints firewall and kernel diagnostics (nftables rules with counters, iptables, firewalld, fail2ban) when the DoH checks fail.

## 2.8.2

### Security

- The tests no longer call `eval` on rendered templates. `tests/test_wireguard_keys.py` and `tests/test_dkim_selector.py` use `ast.literal_eval`, which accepts only literals and never runs code (DevSkim DS189424, code scanning alerts 369, 328 and 287). The values came from the templates of the role and from fixed test data, so this hardens the tests only. The role itself does not change.

## 2.8.1

### DH parameter size

- The size of the DH parameters is the variable `dhparam_size`. The default stays 4096 bits, so a server is unchanged. The tests set 2048 bits, because generating 4096 bits took more than 19 minutes of one CPU on the runner and ended the ACME job at its time limit.
- A test (`tests/test_dhparam_size.py`) checks the default and the size in the tests.

## 2.8.0

Draft for the owner to review. The entries come from the commit messages, the notes in `todo/` and the list of changed files against `main`. They were not checked line by line against the diffs, so check each one before the release. Entries marked (to check) rest on filenames or notes only.

### What is new

- The role runs in a Docker container (`Dockerfile`, `docker/`, `docs/container.md`). A full build test deploys the whole role in such a container, with a test certificate authority (Pebble), and checks the mail ports 25, 587 and 993 and the certificate. The test passes (full build on `e0b39d2c9`).
- The full build test also checks that MariaDB, Postfix, Dovecot, Apache, fail2ban, OpenDKIM and OpenDMARC run, that the WireGuard port is open, that the state sits on a volume with `secrets.yml`, and that the config mount is gone after the run.
- New variables for the certificate authority: `acme_directory`, `lego_ca_certificates` and `lego_ca_server_name`. They let the role get its certificates from another authority, for example a test one. `README.md` describes them.
- WireGuard client configs get their routes and addresses from one place. Both VPN address pools are numbered once, and the role refuses two clients with the same address.
- WireGuard QR codes are made with the real `qrencode` (the configuration goes in through standard input). At the end of the run the role prints the QR code of every VPN client as text. Warning: a printed QR code contains the private key of the client, so it can end up in the console output and the journal. Set `wireguard_print_qr_codes: false` to turn the printing off.
- Service jobs run from systemd units and timers: certificate renewal, the AIDE check, the daily Postfix report, imapsync and imapdedup. A failed unit sends a notification by mail.
- Backups: each backup unit starts after its service and requires it. A deploy backs up and stops before it changes anything, and a test checks that the run stops before any service is stopped if the backup fails.
- DNS and certificates: the role waits for the DNS services before it asks for certificates, and the DNS services start in a fixed order (PowerDNS, then the recursor, then DNSDist). A test checks the order. The DKIM selector is chosen from the keys that exist, and the role waits until the DKIM record in DNS is the wanted one before it goes on.
- fail2ban gets two more jails: `postfixadmin` and `vsftpd`. The role creates the log file of `vsftpd` first, because fail2ban stops when a log file is missing.
- FTP: passive mode ports are opened by a firewall unit that starts after vsftpd, so only vsftpd receives on them.
- The services that read MariaDB start after it: PowerDNS, Postfix and Dovecot get a systemd drop-in with `After=` and `Wants=` on `mariadb.service`. It is `Wants=`, not `Requires=`, so a restart of MariaDB does not restart them. Nothing ordered them before, so after a reboot the first mail lookups or logins could fail until MariaDB was up. A test checks the drop-ins.

### What changed

- WireGuard clients keep their keys. A client that has no keys in the `vpn` list used to get a new private key and pre-shared key at every run, so its users had to import the config again.
  Now the role reads the keys of the config from the earlier run (`clients/<name>/wg0.conf` in the WireGuard config directory) and keeps them. Keys that you set in the `vpn` list still win. A client without a saved config gets new keys, as before.
- The WebDAV and VPN web pages check passwords through PAM (`mod_authnz_pam`, service `httpd-auth`) instead of `pwauth`. Users log in with their system accounts as before. The old method never worked in the container, because the Apache module for it was not loaded.
- Packages are listed in `files/dnf/*.txt` and `files/python/requirements-*.txt`. `imapdedup` now comes from PyPI and runs in its own Python 3.12 environment (`/opt/mailserver/venv`). The old download from GitHub no longer works.
- The unused EPEL 7 repository and its packages are gone.
- Removed as unused: the certbot renewal config template, the Kronolith `conf.php.j2` template (the role copies `files/horde/kronolith/conf.php` instead), the `mailserver_vpn_clients` filter, `.travis.yml`, the old `tests/test.yml` and `tests/inventory`, and many commented-out blocks and unused `wg_peer` lines.
- The switches `public_dns`, `reset`, `production` and `forgotten_mariadb_root_password` take `true`, `false`, `yes` and `no`, also as command-line text. Before, the text `no` counted as true in several places: `-e production=no` chose the Let's Encrypt production server and `forgotten_mariadb_root_password=no` reset the MariaDB root password. The defaults are `false` now.

### Fixes

- Apache did not start on a fresh system, because the default `ssl.conf` of `mod_ssl` named a localhost certificate and key that did not exist. They are now links to the real certificate and key of the server.
- fail2ban did not run in a fresh container, because the `postfixadmin` filter lacked the `<HOST>` group for the client address. The filter has it now, and a test keeps it.
- The WireGuard port in the tests and docs was wrong (51820). The role listens on 25472/udp by default (`wireguard.listen_port`), and the checks and `docs/container.md` now say so.
- The docs no longer name port 4190 (ManageSieve). The role never served it (`protocols = imap pop3 lmtp`).
- The Apache fail2ban jails did not read the error logs of the virtual hosts (`webdav_error.log`, `vpn_error.log` and the others), because the EL default path matches only names that end in `error_log`. They read `/var/log/httpd/*error*log` now, so failed WebDAV and VPN logins count too. (to check: the path comes from the fail2ban sources, not from the image; no full build has run on it.)
- Razor registration retries when the network connection drops.
- amavisd could not read the SpamAssassin rules and the ClamAV database when the update tools created them with strict permissions. The role makes both readable.
- Creating the OS users failed with newer Ansible versions (`groups` and `append`, and some undefined values in comments). The role now sets them only when needed.
- The role-run checks wait up to 30 seconds for a mail port after the last restart.

### Tests and tooling

- New full build workflow, new VPN routing, address and QR code tests, and unit tests for the CI log tools, DKIM, DNSDist, FTP, package state, service order and WireGuard keys.
- The CI logs are published as JSON on the `ci-results` branch.

### Upgrading from 2.7.x

- Read the variable changes in `defaults/main.yml` (about 150 lines changed) before the first run.
- The WebDAV and VPN logins now depend on PAM. Check that a login works after the first run.
- If you do not want QR codes in the console output, set `wireguard_print_qr_codes: false` first.
