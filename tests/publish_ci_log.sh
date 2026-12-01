#!/usr/bin/env bash
# Add masked CI log files to a log branch without rewriting its history.
# Usage: publish-ci-log.sh SOURCE_DIR COMMIT_MESSAGE
# Every file under SOURCE_DIR is copied to the same relative path on the branch.
# Environment: GITHUB_TOKEN and GITHUB_REPOSITORY select the remote, or set
# CI_LOG_REMOTE directly. CI_LOG_BRANCH (default ci-results) and
# CI_LOG_ATTEMPTS (default 3) tune the branch and the retries. CI_LOG_CLEAN
# lists paths on the branch (separated by spaces) that are removed before the
# copy, so files of an earlier run do not stay next to the current ones.
set -eu

source_dir="${1:?usage: publish-ci-log.sh SOURCE_DIR COMMIT_MESSAGE}"
message="${2:?usage: publish-ci-log.sh SOURCE_DIR COMMIT_MESSAGE}"
branch="${CI_LOG_BRANCH:-ci-results}"
attempts="${CI_LOG_ATTEMPTS:-3}"
remote="${CI_LOG_REMOTE:-}"
clean="${CI_LOG_CLEAN:-}"
if [ -z "$remote" ]; then
	remote="https://x-access-token:${GITHUB_TOKEN:?GITHUB_TOKEN is not set}@github.com/${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is not set}.git"
fi

source_dir="$(cd "$source_dir" && pwd)"
base="$(mktemp -d)"
trap 'rm -rf "$base"' EXIT

attempt=1
while [ "$attempt" -le "$attempts" ]; do
	work="$base/attempt-$attempt"
	mkdir "$work"
	cd "$work"
	git init -q .
	git config user.name "${CI_LOG_AUTHOR_NAME:-github-actions[bot]}"
	git config user.email "${CI_LOG_AUTHOR_EMAIL:-41898282+github-actions[bot]@users.noreply.github.com}"
	if git fetch -q --depth=1 "$remote" "refs/heads/${branch}" 2>/dev/null; then
		git checkout -q -B "$branch" FETCH_HEAD
	else
		git symbolic-ref HEAD "refs/heads/${branch}"
	fi
	for stale in $clean; do
		rm -rf -- "./${stale}"
	done
	cp -R "$source_dir"/. .
	git add -A
	if git diff --cached --quiet; then
		echo 'No log changes to publish.'
		exit 0
	fi
	git commit -q -m "$message"
	if git push -q "$remote" "HEAD:refs/heads/${branch}"; then
		echo "Published to ${branch}."
		exit 0
	fi
	attempt=$((attempt + 1))
done
echo "Could not publish to ${branch} after ${attempts} attempts." >&2
exit 1
