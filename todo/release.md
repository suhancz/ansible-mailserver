# Release 3.0 and the merge

[Index](../TODO.md)

The final release from this branch is planned as 3.0.0. `VERSION` was set to `3.0.0-rc.1` in c32a779; that records the selected candidate, not a published release. The merge into `main` publishes the version via `.github/workflows/release.yml`, so set `VERSION` to `3.0.0` before the final merge. Commits are squashed into one before the merge. Owner rule (2026-11-27): no merge into `main` and no release until every item of the status files is solved; release candidates are the exception.

- [x] draft PR #65 exists; release workflow, `RELEASING.md`, `VERSION` taken from `main` (2.6.2), workflow hardened (write permission on the job only, no manual inputs for `CKV_GHA_7`, `actions/github-script@main`)
- [x] `main` merged (5172692; Horde-only changes dropped: `tasks/horde_utf8mb4.yml`, the `tasks/horde.yml` change) and again after 2.6.3 (7effafb) in three steps, as the tools cannot make merge commits: a temporary commit (29c31b2) set files differing on both sides (four backup templates, `tasks/backups.yml`, `VERSION`, DevSkim workflow) to `main`; merge without conflicts; then a1aedd8 and eca7618 restored Kolab versions and deleted `tasks/backups.yml`
- [x] owner rule recorded (2026-11-27): no merge and no release until every item is solved; a release candidate is allowed only when `-rc.N` is set explicitly in `VERSION`; a new `-rc` number may follow when a long-term or grouped item is done; fixes are allowed on the branch they fix
- [x] release candidates in `release.yml`: closed by the owner on 2026-12-01 without publishing or verifying `3.0.0-rc.1`. The workflow accepts `-rc.N` in `VERSION` and is configured to publish it as a prerelease; `RELEASING.md` describes the process. A manual run on `feature/kolab` would publish the selected commit's `VERSION` without a merge. The prerelease flag and tag target remain unverified. The final-release and merge rules are unchanged.
- [ ] decide when to number the next release candidate
- [ ] release workflow not run for 3.0.0 (ran for 2.6.3 on `main`)
- [ ] check nothing from the deleted Horde changes is needed (utf8mb4 for Kolab or Roundcube data)
- [ ] compare the branch with `main` for non-Horde changes that did not arrive (old merge base: AIDE, FQCN, linter fixes)
- [ ] keep up to date with `main` (_Update branch_ needs a conflict-free state: set differing files to `main`, merge, restore Kolab versions, delete Horde files again, as for 5172692 and 7effafb)
- [ ] release notes before the merge: the Horde to Kolab move, new variables in `README.md`; `vars/backup_services.yml` is internal
- [ ] decide on a `2.x` maintenance branch (2.x stays on `main` until the merge)
- [ ] before the release, check whether a released actionlint accepts GitHub's `$/` self-repository syntax ([#711](https://github.com/rhysd/actionlint/issues/711), [#732](https://github.com/rhysd/actionlint/pull/732), [#780](https://github.com/rhysd/actionlint/issues/780)): if it does, remove the `self-repository` exception for `tests.yml` in `.github/linters/zizmor.yml`, change the ten `uses: ./.github/workflows/NAME.yml` calls in `.github/workflows/tests.yml` to `$/.github/workflows/NAME.yml`, and check that actionlint and zizmor both pass; if it does not, open an issue in this repository to make that change once actionlint supports it, and add the link of that issue to the comment of the exception
