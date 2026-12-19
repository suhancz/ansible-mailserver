# Work status (index)

Work on `feature/release-2.8`. `TODO.md` and `todo/` are deleted together before the pull request.

Marks: `[x]` done and verified by a test, a CI run or a log; `[ ]` to do; `[ ] in progress:` not verified (waiting for CI, or proven only for an older version). An item closes only on proof.

## Summary

- Items: done 12, in progress 4, to do 6 (22 in total)
- 2026-12-20: the CI report path stays `container/container.json`, no branch
  in the path (decision, `todo/ci.md`; to do 8 to 7, done 10 to 11).
- 2026-12-20: the decision on a `2.x` branch is made: it is created only after
  3.x is released, tracked in issue #77 (to do 9 to 8, done 9 to 10).
- 2026-12-19 (later): `VERSION` is 2.8.0 on this branch and a draft of
  `CHANGELOG.md` is written (done 8 to 9, in progress 2 to 3, to do 12 to 10).
- Categories: done 0, in progress 2, not started 0
- 2026-12-19: the full build passes on `8ab649272` (run 50541466983, 21:57
  UTC): ok=1049, failed=0, ports 25, 587 and 993 and the certificate ok,
  `wg-quick@wg0` started. Closed: the full build, the ACME variables, the
  package lists (in progress 5 to 2, to do 13 to 12, done 4 to 8).
- 2026-12-18: first version of this index (handover).
- 2026-12-18 (later): the first CI results of `90573062d` were read. The full
  build ran and failed at `Install packages` (PowerDNS key); lint failed in
  markdownlint (MD013). Both are fixed and not run. Two items closed on the
  log: `libselinux-utils` and the `python-ldap` image build (in progress 7 to
  6 with the lint item moved back from done: done 2 to 3).

Categories, by priority:

done 7, in progress 1, to do 2 (in progress)
- [CI and tests](todo/ci.md)

done 5, in progress 3, to do 4 (in progress)
- [Release 2.8.0](todo/release.md)

## Goal

A Docker-compatible 2.8.x release of the role from `main`: a full build test that passes, fixes on this branch, `VERSION` 2.8.0 only after the build passes, then `feature/kolab` brought up to date with the released `main`.

## Current state

- Branch `feature/release-2.8`, last code commit `c93604e6a` (full build workflow); the commit that carries this index follows it. `VERSION` is not changed; nothing is released.
- Lint passes on `16257961e` and `576452c27`.
- The full build gets further with each fix: PowerDNS key (fixed), `phpunit7`
  in the PHP 7.4 list (fixed), then `Install EL7 packages` failed because the
  EPEL 7 repository is archived; the task is removed (unused), not run. Details
  in [ci](todo/ci.md).
- `tests.yml` of this branch: run 1319 is green in the GitHub app, its log is
  not read.
- Pushes go to `feature/*` only; `main` is not allowed.

## Open decisions

- Super-Linter: stay on v5 or move to the latest (see [ci](todo/ci.md)).
- A `2.x` maintenance branch (see [release](todo/release.md)).

## Resume prompt

Read `TODO.md`, `todo/ci.md` and `todo/release.md`. Fetch origin and read
`container/container.json` and `lint.json` on `ci-results`; use them only when
their metadata names `feature/release-2.8` and the commit. Fix the first
failing task of the full build on this branch, push, and repeat until it
passes. Then raise `VERSION` to 2.8.0, write the changelog, finish the reality
check, and tell the owner that the branch is ready. Do not push to `main`.
