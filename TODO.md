# Work status (index)

Work on `feature/release-2.8`. `TODO.md` and `todo/` are deleted together before the pull request.

Marks: `[x]` done and verified by a test, a CI run or a log; `[ ]` to do; `[ ] in progress:` not verified (waiting for CI, or proven only for an older version). An item closes only on proof.

## Summary

- Items: done 16, in progress 8, to do 5 (29 in total)
- 2026-12-25 (dyndns-sync check passed in CI): the full build of `a0958723dc`
  is green and all ten steps of `tests/dyndns_sync_check.sh` passed on a real
  PowerDNS and Apache (both runs of the service, both includes, the address
  list with group `dnsdist` and mode 640, the record of `bob` in the include of
  every zone and the address list but not in the include of the admin, Apache
  active). The format of `pdnsutil list-zone` is confirmed for an A record. Not
  exercised in CI: AAAA records and the rollback after a failed configtest. The
  lint of the pull request is green too. The "to do" in the entry of the CI of
  `65b012fbb7` (a check of the files) is done.
- 2026-12-25 (dyndns-sync check written): `tests/dyndns_sync_check.sh` runs in
  the container after the DoH checks of the full mode (`check_dyndns_sync` in
  `tests/container_deploy.sh`) and reads the first run, both includes and the
  address list, then adds a record to the zone of `bob` and reads a second
  run. It ran by hand once against stand-in commands only; its first real run
  is the next full build. 177 unit tests pass. The format of `pdnsutil
list-zone` stays unconfirmed until that run.
- 2026-12-25 (CI of `65b012fbb7` read): everything is green: the lint of the
  pull request (115 linter runs, 0 failed), the full build, the ACME, recursor
  and Boulder tests and the unit tests. The full build ran the `dyndns-sync`
  task, but the task cannot fail (`failed_when: false`) and nothing checks the
  includes or the address list, so the run does not prove the script. To do:
  a check in the container test that reads the three files and the log of
  `dyndns-sync.service`.
- 2026-12-25 (lint of `01544d3cde` read): only shellcheck and shfmt were still
  red, both for `templates/dyndns/dyndns-sync.sh.j2`, which they read as shell.
  The template has no Jinja tag line now (quoted assignments and the shell
  variable `exempt_doh`) and uses tabs. The script ran once by hand with
  stand-in commands (includes, address list, rollback and failed read as
  intended); the real `pdnsutil list-zone` format is still not confirmed. 173
  unit tests pass, two of them render the template with Jinja2 and read it
  with `bash -n`. The lint of the new commit is not read yet.
- 2026-12-25 (DoH rate limit written, branch `feature/boulder-2.8.3`, PR
  #80): the rate-limiting item in `todo/doh.md` is in progress (to do 6 to
  5, in progress 7 to 8). It is done in DNSDist, not in Apache: 10 DoH
  queries per second per client, VPN and dyndns sources exempt, and the new
  script `dyndns-sync` keeps the exempt addresses and the `Require
forward-dns` includes of the vhosts current (`CHANGELOG.md` 2.9.0).
  PowerAdmin admits the machines of every dyndns zone, PostfixAdmin only
  those of the admin. 169 unit tests pass locally; nothing has run on a
  server or in CI, and the format of `pdnsutil list-zone` is not confirmed.
- 2026-12-25 (nft check written): the `nft -c` item is in progress (to do 7
  to 6, in progress 6 to 7). `tasks/ftp.yml` checks the file with
  `validate:` (without the cgroup line) and the job `nft-ftp-passive` checks
  the whole file; neither has run. 143 unit tests pass locally.
- 2026-12-25 (later): the `shfmt` check is closed (lint green, done 15 to
  16); the `nft -c -f` check stays to do (`todo/doh.md`). The version is
  2.9.0 (`1062aa6309`): the 2.8.3 section of `CHANGELOG.md` is the 2.9.0
  section now. 141 unit tests pass.
- 2026-12-25 (DoH timeout, branch `feature/boulder-2.8.3`, PR #80): two new
  items in `todo/doh.md`: the passive-port fix (`3527663f72`, in progress;
  the full build of `37918070fc` passes, one run) and the unrun `nft -c` and
  `shfmt` checks (to do). The DoH checks pass again, so the rate-limiting item
  may start (in progress 5 to 6, to do 6 to 7). The branch name above is
  older than this entry: work is on `feature/boulder-2.8.3` now.
- 2026-12-24 (DoH): new item in `todo/doh.md`: rate limiting for DoH on the
  Apache side, to do after the DoH checks of the full build pass (to do 5 to
  6).
- 2026-12-20 (fail2ban and start order read): no count changes, the item stays
  in progress. Findings are in `todo/release.md`: 28 jails on; the order of the
  DNS services has a test now (`DnsOrderTest` in
  `tests/test_service_order.py`, commit `982524b47`); the other services rely
  on the units of the distribution; two decisions are open for the owner
  (ordering for the services that depend on a database or LDAP, and a jail for
  the WebDAV and VPN logins).
- 2026-12-20 (CI of `14308d48f` read, lint fixed): the full build passes again
  (runs 50579565710 and 50579569422, about 17 minutes each, the job result is
  the proof; the log was not read), so the full build item is closed (release 4
  to 5 done, 5 to 4 in progress; done 14 to 15, in progress 6 to 5). The
  cause of the earlier red build was the filter
  `files/fail2ban/postfixadmin.conf` without a `<HOST>` group (fixed in
  `992df375f`, test `tests/test_fail2ban_filters.py`, also on `feature/kolab`
  in `64dc0c1d2`). The pull request lint of `14308d48f` (run 50579569438) was
  red with four findings, all fixed in `a54f32f70` (pushed, the lint run is
  not read yet): black (`tests/test_wireguard_keys.py`), shellcheck SC2043
  (`tests/container_deploy.sh`), markdownlint MD013 and textlint
  (`CHANGELOG.md`). The CI item stays in progress until those runs are read.
- 2026-12-20 (later): the firewall entry has a unit test
  (`tests/test_firewall_entry.py`; CI 9 to 10 done, to do 3 to 2).
- 2026-12-20 (reality check): the full build item goes back to in progress
  (runs 50556615300 and 50563926772 are red). `tasks/`, `handlers/` and
  `defaults/` are lint clean; the boolean switches have a test
  (`tests/test_boolean_switches.py`); the firewall entry has no test yet
  (`todo/ci.md`). Done 13 (release 5 to 4, CI 8 to 9), in progress 3 to 6, to
  do 6.
- 2026-12-20: the CI report path stays `container/container.json`, no branch
  in the path (decision, `todo/ci.md`; to do 8 to 7, done 10 to 11).
- 2026-12-20: the decision on a `2.x` branch is made: it is created only after
  3.x is released, tracked in issue #77 (to do 9 to 8, done 9 to 10).
- 2026-12-19 (later): `VERSION` is 2.8.0 on this branch and a draft of
  `CHANGELOG.md` is written (done 8 to 9, in progress 2 to 3, to do 12 to 10).
- Categories: done 0, in progress 2, not started 0
- 2026-12-19: the full build passes on `8ab649272` (run 50541466983, 21:57
  UTC): ok=1049, failed=0, ports 25, 587 and 993 and the certificate OK,
  `wg-quick@wg0` started. Closed: the full build, the ACME variables, the
  package lists (in progress 5 to 2, to do 13 to 12, done 4 to 8).
- 2026-12-18: first version of this index (handover).
- 2026-12-18 (later): the first CI results of `90573062d` were read. The full
  build ran and failed at `Install packages` (PowerDNS key); lint failed in
  markdownlint (MD013). Both are fixed and not run. Two items closed on the
  log: `libselinux-utils` and the `python-ldap` image build (in progress 7 to
  6 with the lint item moved back from done: done 2 to 3).

Categories, by priority:

done 10, in progress 1, to do 2 (in progress)

- [CI and tests](todo/ci.md)

done 5, in progress 4, to do 3 (in progress)

- [Release 2.8.0](todo/release.md)

done 1, in progress 3, to do 0

- [DNS over HTTPS](todo/doh.md)

## Goal

A Docker-compatible 2.8.x release of the role from `main`: a full build test that passes, fixes on this branch, `VERSION` 2.8.0 only after the build passes, then `feature/kolab` brought up to date with the released `main`.

## Current state

- Branch `feature/release-2.8`; the last code commit is `a54f32f70` (the four
  lint fixes); the commit that carries this index is `2d2fb542c`, and both
  are pushed. `VERSION` is 2.8.0 on the branch; nothing is released and
  `main` is untouched.
- Full build: green on `14308d48f` (runs 50579565710 and 50579569422). The
  log of those runs was not read; the milter and OCSP lines below come from
  the earlier run 50570971964. The runs on `a54f32f70` are not read either.
- `tests.yml`: every job is green on `14308d48f` (unit, the six systemd
  tests, the VPN routing test, which is blocking, and the backup templates).
- Lint (Super-Linter v5 in CI): the push lint (run 50579565609) is green. The
  pull request lint (run 50579569438) was red; its four findings are fixed in
  `a54f32f70` and the new run is not read. `lint.json` says "linter runs: 0"
  and `lint/index.json` is empty by owner decision (per-linter reports stay
  empty with Super-Linter v5); the findings are in `lint/super-linter.json`:
  the summary at its top lists the lines "Found errors in [linter]", and the
  finding follows that line. Why the push lint is green and the pull request
  lint was not is not known.
- The unit tests pass locally: 96. `black` reports no change for `tests/`.
  shellcheck, markdownlint and textlint have no local check in the connector.
- Seen in the log of run 50570971964: Postfix reports connection refused for
  the milters on 127.0.0.1:8891 and 8893 (03:22 and 03:26 UTC) while the test
  mail was delivered (`milter_default_action = accept`). In progress: the
  role starts opendkim and opendmarc only through handlers, and the full
  build did not check them; `ae805ee50` adds both to `services` in
  `tests/container_deploy.sh`. Closes when the full build of that commit is
  green; if it is red on `service-opendkim` or `service-opendmarc`, the
  daemons need a fix. Not investigated: Apache logs AH02218 (no OCSP URI) for
  the Pebble certificates.
- Pushes go to `feature/*` only; `main` is not allowed.

## Open decisions

- None. Decided by the owner: Super-Linter v5 stays for 2.8.0, the CI report
  path stays `container/container.json`, and a `2.x` branch comes only after
  3.x (issue #77).
- Suggestion for the owner (`AGENTS.md`, MCP rule): a read-only tool
  `git_show_grep(ref, path, pattern, context, max_matches)` for the mrak MCP
  server, and `shellcheck`, `markdownlint` and `textlint` in `run_check`. The
  logs on `ci-results` are up to 1.5 MB; `git_show` reads them in slices, and
  finding the four lint findings cost about thirty reads.

## Resume prompt

Read `AGENTS.md`, `TODO.md`, `todo/ci.md` and `todo/release.md`. Fetch
origin and read `lint.json` and the unit and systemd reports on
`ci-results`; use a log only when its metadata names `feature/release-2.8`
and the commit (the head is `a54f32f70` or the commit of this index). Check
the runs of the head commit with the pull request checks: if the pull request
lint is green, close the CI item in `todo/ci.md`; if it is red, read the
findings in `lint/super-linter.json` as described above and fix them. If a
full build of the head fails again, read the diagnose lines (they start with
`##### diagnose:`; fail2ban follows the line `testhost: fail2ban (journal,
last 30 lines)`). Then read the order of the other services (fail2ban item),
let the owner check the entries marked (to check) in `CHANGELOG.md`, look at
the two log lines above (milters, OCSP), and tell the owner that the branch is
ready. Do not push to `main`; the owner merges and releases.
