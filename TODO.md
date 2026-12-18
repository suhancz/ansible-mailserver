# Work status (index)

Work on `feature/release-2.8`. `TODO.md` and `todo/` are deleted together before the pull request.

Marks: `[x]` done and verified by a test, a CI run or a log; `[ ]` to do; `[ ] in progress:` not verified (waiting for CI, or proven only for an older version). An item closes only on proof.

## Summary

- Items: done 3, in progress 6, to do 11 (20 in total)
- Categories: done 0, in progress 2, not started 0
- 2026-12-18: first version of this index (handover).
- 2026-12-18 (later): the first CI results of `90573062d` were read. The full
  build ran and failed at `Install packages` (PowerDNS key); lint failed in
  markdownlint (MD013). Both are fixed and not run. Two items closed on the
  log: `libselinux-utils` and the `python-ldap` image build (in progress 7 to
  6 with the lint item moved back from done: done 2 to 3).

Categories, by priority:

done 3, in progress 3, to do 2 (in progress)
- [CI and tests](todo/ci.md)

done 0, in progress 3, to do 9 (in progress)
- [Release 2.8.0](todo/release.md)

## Goal

A Docker-compatible 2.8.x release of the role from `main`: a full build test that passes, fixes on this branch, `VERSION` 2.8.0 only after the build passes, then `feature/kolab` brought up to date with the released `main`.

## Current state

- Branch `feature/release-2.8`, last code commit `c93604e6a` (full build workflow); the commit that carries this index follows it. `VERSION` is not changed; nothing is released.
- `90573062d` (CI read on `ci-results`): lint failed (markdownlint MD013 in
  `TODO.md` and `todo/release.md`); the full build failed at `Install
  packages` (PowerDNS key 0xFD380FBB). Both fixes are in the commit after it,
  not run.
- `tests.yml` of this branch has no published result yet; its `systemd/` and
  `unit/` logs on `ci-results` are from `feature/kolab`.
- The role gets past `getenforce` now (`libselinux-utils`) and runs 30 tasks in
  the container before the PowerDNS key failure.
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
