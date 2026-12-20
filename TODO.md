# Work status (index)

Work on `feature/release-2.8`. `TODO.md` and `todo/` are deleted together before the pull request.

Marks: `[x]` done and verified by a test, a CI run or a log; `[ ]` to do; `[ ] in progress:` not verified (waiting for CI, or proven only for an older version). An item closes only on proof.

## Summary

- Items: done 14, in progress 6, to do 5 (25 in total)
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

- Branch `feature/release-2.8`; the last pushed code commit is `cc8cfa70e`, and
  the commit that carries this index follows it. `VERSION` is 2.8.0 on the
  branch; nothing is released and `main` is untouched.
- `ansible-lint` of the connector passes on `tasks/`, `handlers/` and
  `defaults/` (production profile). The super-linter of CI was not read for
  the commits after `576452c27`.
- The unit tests pass locally (86). The full build is red on `c23c751c1`
  (fail2ban exits with 255, cause unknown; the WireGuard port is fixed in
  `5bd2b5052`) and has not run on the commits after it.
- `tests.yml`: run 50553741302 on `618ca1397` was green in all eight suite
  reports; the later commits have not been read.
- Pushes go to `feature/*` only; `main` is not allowed.

## Open decisions

- None. Decided by the owner: Super-Linter v5 stays for 2.8.0, the CI report
  path stays `container/container.json`, and a `2.x` branch comes only after
  3.x (issue #77).

## Resume prompt

Read `AGENTS.md`, `TODO.md`, `todo/ci.md` and `todo/release.md`. Fetch
origin and read `container/container.json`, `lint.json` and the unit and
systemd reports on `ci-results`; use a log only when its metadata names
`feature/release-2.8` and the commit. If no full build has run on the head
commit, start one. Find why `fail2ban.service` exits with 255 (the diagnose
output now has the end of `/var/log/fail2ban.log`), fix it, push, and repeat
until the full build, `tests.yml` (with the VPN routing test, now blocking)
and lint pass on the head commit. Then let the owner check the entries marked
(to check) in `CHANGELOG.md`, finish the reality check, and tell the owner
that the branch is ready. Do not push to `main`; the owner merges and releases.
