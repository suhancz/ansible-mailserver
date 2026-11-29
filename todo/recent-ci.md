# Recent CI and lint follow-ups

Companion to [the work-status index](../TODO.md), not a replacement. Existing
items and counts are unchanged pending a category-by-category reconciliation.

## Verified

- [x] Verify the EL 8 metadata schema fix: the lint log for `4d032c8` no
  longer reports `schema[meta]` after removal of its ignore entry.
- [x] Verify the test-role lookup fix: the PR lint log for `baf90ad` loads the
  custom ansible-lint config and passes without `syntax-check[specific]`.
- [x] Verify the Tests jobs for `b57379d`: both runs passed the unit tests,
  whole-role syntax check, address derivation, backup templates, and systemd
  backup and restore. This does not verify backups on a deployed server.

## In progress

- [ ] in progress: Verify the seven `meta/main.yml` line-length fixes against
  a lint log for `b57379d` or a later commit that checks the file.
- [ ] in progress: Verify the `linter.yml` line-length cleanup and successful
  log publication against the lint run for `eccf918` or the current head.
- [ ] in progress: Confirm `SHELL_SHFMT` explicitly passed for the WireGuard
  templates. `BASH` passed in the `baf90ad` PR lint log.

## To do

- [ ] Check the current head's full lint output before triaging the remaining
  YAML warnings. The `baf90ad` excerpt was truncated; it showed long lines in
  `tests.yml` and DNS tasks, braces in DNS tasks, and indentation in `dyndns.yml`.
- [ ] If still reported, start with comment-only line wrapping in `tests.yml`.
  Handle embedded scripts separately and preserve their behavior.
- [ ] Check whether yamllint and Prettier agree on empty collections before
  changing `permissions: {}` or the empty lists in `meta/main.yml`.
