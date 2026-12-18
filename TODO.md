# Work status (index)

Work on `feature/release-2.8`. `TODO.md` and `todo/` are deleted together before the pull request.

Marks: `[x]` done and verified by a test, a CI run or a log; `[ ]` to do; `[ ] in progress:` not verified (waiting for CI, or proven only for an older version). An item closes only on proof.

## Summary

- Items: done 2, in progress 7, to do 11 (20 in total)
- Categories: done 0, in progress 2, not started 0
- 2026-12-18: first version of this index (handover).

Categories, by priority:

done 2, in progress 4, to do 2 (in progress)
- [CI and tests](todo/ci.md)

done 0, in progress 3, to do 9 (in progress)
- [Release 2.8.0](todo/release.md)

## Goal

A Docker-compatible 2.8.x release of the role from `main`: a full build test that passes, fixes on this branch, `VERSION` 2.8.0 only after the build passes, then `feature/kolab` brought up to date with the released `main`.

## Current state

- Branch `feature/release-2.8`, last code commit `c93604e6a` (full build workflow); the commit that carries this index follows it. `VERSION` is not changed; nothing is released.
- Lint is clean on `c93604e6a` (read from `ci-results`).
- The full build and `tests.yml` of this branch have no published result yet; the `ci-results` logs of tests and container are from `feature/kolab`.
- The first failure of the 2.x role in a container was seen in the baseline probe of `feature/kolab`: `getenforce` missing; `libselinux-utils` is added here.
- Pushes go to `feature/*` only; `main` is not allowed.

## Open decisions

- Super-Linter: stay on v5 or move to the latest (see [ci](todo/ci.md)).
- A `2.x` maintenance branch (see [release](todo/release.md)).

## Resume prompt

Read `TODO.md`, `todo/ci.md` and `todo/release.md`. Fetch origin and read `container/container.json` and `lint.json` on `ci-results`; use them only when their metadata names `feature/release-2.8` and the commit. Fix the first failing task of the full build on this branch, push, and repeat until it passes. Then raise `VERSION` to 2.8.0, write the changelog, finish the reality check, and tell the owner that the branch is ready. Do not push to `main`.
