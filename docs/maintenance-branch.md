# The 2.x maintenance branch

`feature/release-2.x` is the branch of the 2.x line. While `main` is on 2.x, it only follows `main`: nobody commits to it. After 3.0 is released it is the place for fixes of 2.x.

## How it works now

- A release is published when `VERSION` changes on `main` (`.github/workflows/release.yml`). A push to `feature/release-2.x` does not publish a release. It did once: the push of 2.9.3 to this branch published release 2.9.3, which `main` did not have.
- After the release of `main`, the job `sync-maintenance-branch` merges `main` into `feature/release-2.x`, but only while `VERSION` of `main` starts with `2`. When `main` is on 3.0 the job logs that the branch lives on its own and does nothing.
- The CI of a push to `feature/release-*` runs the full build (`full-build.yml`).
- To change the branch, make a branch from it (for example `feature/release-2.9.4`), open a pull request into `main`, and let the sync bring the change back. Commit messages follow Conventional Commits (the lint job runs commitlint over every commit of the push), so a message such as `2.9.3: ...` fails it.

## The ruleset that protects it

A ruleset keeps people (and tools) from pushing to the branch by hand. Set it up in the GitHub web interface: Settings, Rules, Rulesets, New ruleset, New branch ruleset. The settings of a repository are not in the code, so this file is the record.

1. Name: `maintenance branch 2.x`. Enforcement status: Active.
2. Target branches: Add target, Include by pattern, `feature/release-2.x`.
3. Rules: turn on Restrict deletions and Block force pushes. These two need no bypass and are safe at once.
4. Rules for the second step, only after the sync job has a bypass (see below): turn on Restrict updates. Only the actors of the bypass list can push to the branch then.
5. Bypass list: Add bypass, choose the repository admin role (for emergencies and for the work after 3.0) and, for the sync job, a GitHub App (see below). Choose Always allow for the App.

The sync job pushes with the `GITHUB_TOKEN` of the workflow. That token cannot be put on a bypass list, so Restrict updates would stop the sync with a 403. Do not turn Restrict updates on before the job uses another identity:

1. Create a GitHub App (Settings of the account, Developer settings, GitHub Apps) with the repository permission Contents: read and write, and no webhook. Install it on this repository only. Make a private key (a `.pem` file).
2. Create the environment `automation` (Settings, Environments) and limit its deployment branches to `main`. A secret of the repository can be read by a workflow of any branch, which could then use the App to push to the protected branch; the secret of an environment is only given to a job that uses the environment, and the branch rule keeps that to `main`. Do not add required reviewers: every release would wait for an approval.
3. In that environment, add the variable `APP_ID` (the App ID, a number, on the page of the App) and the secret `APP_PRIVATE_KEY` (the whole `.pem` file). Environment names cannot be renamed; to change one, make a new environment and copy the values.
4. The job `sync-maintenance-branch` of `release.yml` already uses the environment: `environment: automation`, a step with `actions/create-github-app-token` that runs when `APP_ID` is set, and the token as the `github-token` of the merge step. While the variable is missing, the step is skipped and the merge uses the token of the workflow, so the job keeps working until the ruleset is turned on. The `contents: write` permission stays, as `tests/test_release_workflow.py` requires; the job `release` has no environment, so the key reaches the sync job only.
5. Add the App to the bypass list of the ruleset (Always allow), then turn on Restrict updates.
6. Check it by publishing a release on `main` and reading the log of the sync job: the step `Make the token of the GitHub App` must run, and the merge must not get a 403.

Without the App, steps 1 to 3 of the ruleset (deletions, force pushes) and the release trigger of `release.yml` are the protection.

## After 3.0 is released

When `main` has `VERSION` 3.0.0, the branch has to carry 2.x alone. What to change, in this order:

1. Let the sync stop. The job already does nothing when `VERSION` of `main` is not 2. Merge `main` into the branch one last time before the 3.0 release if 2.x needs the last changes, because no later merge will happen. When nothing in 2.x needs the sync any more, delete the job and its test from `release.yml` on `main`.
2. Change the ruleset. The App and the environment `automation` are not needed for the sync any more (remove the job, or keep the environment for other automation). Replace Restrict updates by Require a pull request before merging and Require status checks to pass (the lint and full-build checks), so fixes of 2.x go through a pull request into `feature/release-2.x`. Keep Restrict deletions and Block force pushes.
3. Publish releases of 2.x by hand. Open Actions, Publish release, Run workflow, and choose `feature/release-2.x` as the branch. The workflow publishes the `VERSION` of that branch (see `RELEASING.md`). Raise `VERSION` in the pull request, as before, with a 2.x number that is higher than the last 2.x release. Do not add the branch back to the `push` trigger, unless a release on every `VERSION` change is wanted.
4. Do not let a 2.x release become the latest release. The API call of the workflow does not set `make_latest`, and GitHub marks a new release as the latest by default, so release 2.9.5 would replace 3.0.0 as Latest on the releases page. Add `make_latest: 'false'` to the call of `createRelease` in the copy of `release.yml` on the maintenance branch (and its test), or set the old release back by hand after publishing. This is from the documentation of the API and was not tried here.
5. Check the other workflows. `full-build.yml` runs for pushes to `feature/release-*` and `release/**`, so it covers the branch. The other workflows name `main` in their `branches` lists (`tests-boulder.yml`, `devskim.yml`, `linter.yml`, and the pull request trigger of `full-build.yml`). Add `feature/release-2.x` to the lists of the pull request triggers on the maintenance branch, or its pull requests get no lint. Which of these lists belong to a pull request and which to a push was not read here.
6. Check what the upgrade tests use as the 2.x side. `upgrade-test.yml` does not name this branch. If it installs 2.x from a tag or from a branch, make sure that it still finds the last 2.x release.
7. Say in the readme and in `CHANGELOG.md` which versions are supported. The changelog of the branch lists 2.x releases only; the entries of 3.x stay on `main`.

## What went wrong on 2026-12-28

A push of `VERSION` 2.9.3 to `feature/release-2.x` published release 2.9.3, because the branch was in the `push` trigger of the release workflow, and `main` did not have that commit. The commit also failed two lint checks: commitlint (the message was not a Conventional Commit; the commit is in history and cannot be changed, so squash the pull request into `main`) and prettier (`tasks/wireguard.yml` had old formatting that the change brought out). Release 2.9.4 takes the branch out of the trigger, formats the file and adds this page; the change of 2.9.3 stays.
