# Work status (index)

Work on `feature/release-2.8`. `TODO.md` and `todo/` are deleted together before the pull request.

Marks: `[x]` done and verified by a test, a CI run or a log; `[ ]` to do; `[ ] in progress:` not verified (waiting for CI, or proven only for an older version). An item closes only on proof.

## Summary

- Items: done 14, in progress 6, to do 5 (25 in total)
- 2026-12-20 (reality check 2 and handover): the cause of the red full build
  is found in the log of run 50570971964 (`b2cbfa7`): the filter
  `files/fail2ban/postfixadmin.conf` had no `<HOST>` group, fail2ban refuses it
  at start, shuts down with every jail and `fail2ban.service` exits with 255.
  Fixed in `992df375f` with a test (`tests/test_fail2ban_filters.py`, also on
  `feature/kolab` in `64dc0c1d2`). No item is closed: the run on `992df375f`
  (full build 50579183168 and 50579187927, started 04:08 UTC) was not read. The
  counts above are unchanged on purpose.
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

done 4, in progress 5, to do 3 (in progress)
- [Release 2.8.0](todo/release.md)

## Goal

A Docker-compatible 2.8.x release of the role from `main`: a full build test that passes, fixes on this branch, `VERSION` 2.8.0 only after the build passes, then `feature/kolab` brought up to date with the released `main`.

## Current state

- Branch `feature/release-2.8`; the last pushed code commit is `992df375f`, and
  the commit that carries this index follows it. `VERSION` is 2.8.0 on the
  branch; nothing is released and `main` is untouched.
- Full build: red on `b2cbfa7` (runs 50570971964 and 50570976793). The deploy
  ran through (httpd, amavisd and Dovecot LMTP delivery are in the log; the
  WireGuard port 25472 is fixed), and the only failed unit is
  `fail2ban.service` (the filter, see Summary). The run on `992df375f` is
  queued or running and has not been read. Last green full build: `8ab649272`.
- Lint (Super-Linter in CI): red on `b2cbfa7` (run 50570976753), and
  `lint.json` lists 0 linter runs, so the cause is not known; the details are
  in `lint/super-linter.json` (1.9 MB) on `ci-results`, not read. The lint run
  on `992df375f` is not read either. `ansible-lint` of the connector passes on
  `tasks/`, `handlers/` and `defaults/` (production profile).
- `tests.yml`: every job is green on `b2cbfa7` (unit, the six systemd tests,
  the VPN routing test, which is blocking now, and the backup templates);
  not read for `992df375f`.
- The unit tests pass locally: 92 (86 and the 6 of
  `tests/test_fail2ban_filters.py`).
- Seen in the log of run 50570971964 and not investigated: Postfix reports
  connection refused for the milters on 127.0.0.1:8891 and 8893 (03:22 and
  03:26 UTC) while the test mail was delivered; Apache logs AH02218 (no OCSP
  URI) for the Pebble certificates.
- Pushes go to `feature/*` only; `main` is not allowed.

## Open decisions

- None. Decided by the owner: Super-Linter v5 stays for 2.8.0, the CI report
  path stays `container/container.json`, and a `2.x` branch comes only after
  3.x (issue #77).
- Suggestion for the owner (`AGENTS.md`, MCP rule): a read-only tool
  `git_show_grep(ref, path, pattern, context, max_matches)` for the mrak MCP
  server. The logs on `ci-results` are up to 1.9 MB; `git_show` reads them in
  slices, and finding one section cost about a dozen reads.

## Resume prompt

Read `AGENTS.md`, `TODO.md`, `todo/ci.md` and `todo/release.md`. Fetch
origin and read `container/container.json`, `lint.json` and the unit and
systemd reports on `ci-results`; use a log only when its metadata names
`feature/release-2.8` and the commit (the head is `992df375f` or the commit
of this index). In `container/container.json` the diagnose lines start with
`##### diagnose:`; the fail2ban block follows the line `testhost: fail2ban
(journal, last 30 lines)`. If the full build of the head passes, close the
full build item and the fail2ban item in `todo/release.md`. If fail2ban still
fails, read its journal and `/var/log/fail2ban.log` first. If lint is red,
read `lint/super-linter.json` (find why no linter ran) and fix it. Then let the
owner check the entries marked (to check) in `CHANGELOG.md`, finish the
reality check (the two milter lines above), and tell the owner that the
branch is ready. Do not push to `main`; the owner merges and releases.
