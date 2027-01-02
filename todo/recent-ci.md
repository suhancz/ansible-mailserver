# Recent CI and lint follow-ups

Companion to [the work-status index](../TODO.md), not a replacement. Existing items and counts are unchanged pending a category-by-category reconciliation.

## Verified

- [x] Verify the EL 8 metadata schema fix: the lint log for `4d032c8` no longer reports `schema[meta]` after removal of its ignore entry.
- [x] Verify the test-role lookup fix: the PR lint log for `baf90ad` loads the custom ansible-lint config and passes without `syntax-check[specific]`.
- [x] Verify the Tests jobs for `b57379d`: both runs passed the unit tests, whole-role syntax check, address derivation, backup templates, and systemd backup and restore. This does not verify backups on a deployed server.
- [x] Verify the `linter.yml` line-length cleanup and log publication: [PR lint for `beadd8b`](https://github.com/suhancz/ansible-mailserver/actions/runs/46263694143) lists the workflow among the changed files, reports success, and published `lint.log`.
- [x] Verify the seven `meta/main.yml` line-length fixes: [PR lint for `a069164`](https://github.com/suhancz/ansible-mailserver/actions/runs/46265253243) published a checked-files section showing yamllint and Prettier exit 0 for the file.
- [x] Confirm `SHELL_SHFMT` explicitly passed for both WireGuard templates: the same run shows shfmt, shellcheck and bash-exec exit 0 for `add-nat-routing.sh.j2` and `remove-nat-routing.sh.j2`.

## Results read after the last reconciliation

Plain notes, not counted items.

- The lint of `b3b5fd8` failed on one `NATURAL_LANGUAGE` finding in `TODO.md`, fixed in `3d5b968`. After the line-length fix for `tests/kolab_aliases.yml` in `005c539`, the [PR lint for `005c539`](https://github.com/suhancz/ansible-mailserver/actions/runs/46320954000) reports success with no yamllint warning in its excerpt, and `test-kolab-aliases.log` reports success with `ok=9 failed=0`. The connector cut the full logs off, so only the excerpts were read. Details are in [lint](lint.md).

## Results read on 2026-12-01

Plain notes, not counted items. For all of them only the log header and the recap excerpt were read; the connector cuts the middle of the logs off.

- `ce9e27a`: 1 of 38 linter runs failed on Black formatting in `tests/split_lint_log.py` and `tests/test_split_lint_log.py`. The formatting-only fix is `69d071f`; its test and lint results were not read.
- `3aa4006`: adds [the Dovecot to Cyrus migration plan](dovecot-to-cyrus.md), documentation only. Its lint result was not read.
- `5d3f4f7`: the Cyrus restore-condition test failed in the job "Restore after a deploy" ([run](https://github.com/suhancz/ansible-mailserver/actions/runs/46576805268)): `ok=130 failed=1`, an assertion failure. The failing task name was not visible in the cut-off log. Reading the code showed the likely cause: the restore with the default of the switch sets the `<name>_backup_path` facts, which last for the rest of the play, so the Cyrus data was restored in every case.
- `29e7cf8`: the fix moves the four cases before the default restore. [Tests](https://github.com/suhancz/ansible-mailserver/actions/runs/46580270587) passed with `ok=155 failed=0`. [Lint](https://github.com/suhancz/ansible-mailserver/actions/runs/46580270610) failed: 1 of 10 linter runs, `YAML_PRETTIER` on `tests/restore_after_deploy.yml`. The log does not show the change that Prettier wants.
- `f81676d`: the four cases are written as block mappings. [Tests](https://github.com/suhancz/ansible-mailserver/actions/runs/46581847178) passed (`ok=155 failed=0 skipped=105`) and [lint](https://github.com/suhancz/ansible-mailserver/actions/runs/46581847099) passed (10 linter runs, 0 failed). This closes the restore-conditions item in [backups](backups.md). The test uses dummy services and sample files, so it does not show that a mailbox can be recovered.

## Closed on 2026-11-30

Evidence for all three: the pull request lint logs of `35a601d`, `005c539` and `d8b1ffa` on `ci-results`, read as excerpts (the connector cuts the full logs off). The excerpt lists warnings last, and it listed yamllint warnings when there were some.

- [x] Check the current head's full lint output before triaging the remaining YAML warnings. The `baf90ad` excerpt was truncated; it showed long lines in `tests.yml` and DNS tasks, braces in DNS tasks, and indentation in `dyndns.yml`. The `a069164` run reported no failed linters. Result: in the log of `35a601d` the only yamllint warnings were three line-length ones in `tests/kolab_aliases.yml`, fixed in `005c539`; the excerpts of `005c539` and `d8b1ffa` list no yamllint warning. Not shown: the full log body.
- [x] If still reported, start with comment-only line wrapping in `tests.yml`. Handle embedded scripts separately and preserve their behavior. Result: not reported any more, so no change was needed.
- [x] Check whether yamllint and Prettier agree on empty collections before changing `permissions: {}` or the empty lists in `meta/main.yml`. Result: `meta/main.yml` shows yamllint and prettier exit 0 in the logs of `a069164`, `005c539` and `d8b1ffa`, and no yamllint warning is reported for `permissions: {}`, so nothing was changed.
