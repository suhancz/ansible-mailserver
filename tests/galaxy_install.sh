#!/usr/bin/env bash
# Installs the collections of a requirements file from Galaxy, three attempts.
# When Galaxy still does not answer, it installs the collections of
# requirements-git.yml in the same folder (the repositories and release tags
# that tests/galaxy_pin.py wrote after the last download from Galaxy) and fails
# only when that fails too.
#
# Usage: galaxy_install.sh REQUIREMENTS_FILE [INSTALL_PATH]

requirements="${1:?usage: galaxy_install.sh REQUIREMENTS_FILE [INSTALL_PATH]}"
git_requirements="$(dirname "${requirements}")/requirements-git.yml"
path_args=()
if [[ -n "${2:-}" ]]; then
	path_args=(-p "$2")
fi

for attempt in 1 2 3; do
	if ansible-galaxy collection install -r "${requirements}" \
		${path_args[@]+"${path_args[@]}"}; then
		exit 0
	fi
	if [[ "${attempt}" -lt 3 ]]; then
		sleep 20
	fi
done

echo "WARNING: Galaxy did not answer three times; trying ${git_requirements}" >&2
if ! grep -q 'type: git' "${git_requirements}" 2>/dev/null; then
	echo "ERROR: ${git_requirements} has no collections to fall back to" >&2
	exit 1
fi
# --no-deps: the dependencies are in the file too, and Galaxy is not asked
if ansible-galaxy collection install --no-deps -r "${git_requirements}" \
	${path_args[@]+"${path_args[@]}"}; then
	echo "WARNING: the collections come from git (${git_requirements}), not from Galaxy" >&2
	exit 0
fi
echo "ERROR: the collections could not be installed from Galaxy or from git" >&2
exit 1
