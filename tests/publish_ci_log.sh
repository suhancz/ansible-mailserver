#!/usr/bin/env bash
# Add masked CI log files to a log branch without rewriting its history.
# Usage: publish-ci-log.sh SOURCE_DIR COMMIT_MESSAGE
# Every file under SOURCE_DIR is copied to the same relative path on the branch.
# The header (first line) of the commit message gets the branch that the logged
# run tested, in parentheses at its end: CI_LOG_RUN_BRANCH, or else
# GITHUB_HEAD_REF, or else GITHUB_REF_NAME. Nothing is added when none of them
# is set or when the header already has it.
# Text logs (*.log) are converted to JSON (*.json) with tests/ci_log_to_json.py
# first, so that they can be searched with jq or grep; a log that already has a
# JSON file next to it stays as it is. CI_LOG_FORMAT=text publishes the text
# files unchanged, CI_LOG_KEEP_TEXT=1 publishes the text next to the JSON.
# A log that is published as JSON only removes the text file of an earlier run
# from the branch, so that no stale text log stays next to the JSON.
# If the conversion fails, the text files are published, so no log is lost.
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
run_branch="${CI_LOG_RUN_BRANCH:-${GITHUB_HEAD_REF:-${GITHUB_REF_NAME:-}}}"
if [ -n "$run_branch" ]; then
	header="${message%%$'\n'*}"
	case "$header" in
	*"(${run_branch})"*) ;;
	*) message="${header} (${run_branch})${message#"$header"}" ;;
	esac
fi
if [ -z "$remote" ]; then
	remote="https://x-access-token:${GITHUB_TOKEN:?GITHUB_TOKEN is not set}@github.com/${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is not set}.git"
fi

here="$(cd "$(dirname "$0")" && pwd)"
source_dir="$(cd "$source_dir" && pwd)"
base="$(mktemp -d)"
trap 'rm -rf "$base"' EXIT

if [ "${CI_LOG_FORMAT:-json}" = json ]; then
	staged="$base/staged"
	mkdir "$staged"
	cp -R "$source_dir"/. "$staged"
	convert=(python3 "$here/ci_log_to_json.py")
	if [ -n "${CI_LOG_KEEP_TEXT:-}" ]; then
		convert+=(--keep-text)
	fi
	if "${convert[@]}" "$staged"; then
		source_dir="$staged"
	else
		echo 'JSON conversion failed; publishing the text logs.' >&2
	fi
fi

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
	while IFS= read -r published; do
		if [ ! -e "$source_dir/${published%.json}.log" ]; then
			rm -f -- "${published%.json}.log"
		fi
	done < <(cd "$source_dir" && find . -type f -name '*.json')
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
