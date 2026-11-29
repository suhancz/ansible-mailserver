# Recent CI and lint follow-ups

Companion to [the work-status index](../TODO.md), not a replacement. Existing items and counts are unchanged pending a category-by-category reconciliation.

## Verified

- [x] Verify the EL 8 metadata schema fix: the lint log for `4d032c8` no longer reports `schema[meta]` after removal of its ignore entry.
- [x] Verify the test-role lookup fix: the PR lint log for `baf90ad` loads the custom ansible-lint config and passes without `syntax-check[specific]`.
- [x] Verify the Tests jobs for `b57379d`: both runs passed the unit tests, whole-role syntax check, address derivation, backup templates, and systemd backup and restore. This does not verify backups on a deployed server.
- [x] Verify the `linter.yml` line-length cleanup and log publication: [PR lint for `beadd8b`](https://github.com/suhancz/ansible-mailserver/actions/runs/46263694143) lists the workflow among the changed files, reports success, and published `lint.log`.

## In progress

- [ ] in progress: Verify the seven `meta/main.yml` line-length fixes. The `beadd8b` lint log lists the file in the merge-conflict check; confirm it in the YAML linter output or worker results before closing.
- [ ] in progress: Confirm `SHELL_SHFMT` explicitly passed for both WireGuard templates. The `beadd8b` lint excerpt names both only in the merge-conflict check, which does not establish shfmt coverage. `BASH` passed in the `baf90ad` PR lint log.

## To do

- [ ] Check the current head's full lint output before triaging the remaining YAML warnings. The `baf90ad` excerpt was truncated; it showed long lines in `tests.yml` and DNS tasks, braces in DNS tasks, and indentation in `dyndns.yml`.
- [ ] If still reported, start with comment-only line wrapping in `tests.yml`. Handle embedded scripts separately and preserve their behavior.
- [ ] Check whether yamllint and Prettier agree on empty collections before changing `permissions: {}` or the empty lists in `meta/main.yml`.
