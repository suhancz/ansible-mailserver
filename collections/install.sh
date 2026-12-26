#!/usr/bin/env bash
# The one script that installs the Ansible collections of the role: the
# server install (install.sh), the Docker image, the converge script and the
# CI jobs call it. It installs the collections of a requirements file from
# Galaxy, three attempts. When Galaxy still does not answer, it installs the
# collections of requirements-git.yml in the same folder (the repositories and
# release tags that tests/galaxy_pin.py wrote after the last download from
# Galaxy) and fails only when that fails too.
#
# The folder is INSTALL_PATH, else the first folder of ANSIBLE_COLLECTIONS_PATH,
# else the default folder of ansible-galaxy. Nothing is downloaded when every
# collection of the requirements is in the folder already, so that a playbook
# run can call this script first without asking Galaxy again. With --upgrade
# the collections are always downloaded and replace older versions (a server
# that ran an older role).
#
# Usage: install.sh [--upgrade] REQUIREMENTS_FILE [INSTALL_PATH]

usage="usage: install.sh [--upgrade] REQUIREMENTS_FILE [INSTALL_PATH]"
upgrade_args=()
if [[ "${1:-}" == --upgrade ]]; then
	upgrade_args=(--upgrade)
	shift
fi
requirements="${1:?${usage}}"
git_requirements="$(dirname "${requirements}")/requirements-git.yml"
install_path="${2:-${ANSIBLE_COLLECTIONS_PATH%%:*}}"
path_args=()
if [[ -n "${install_path}" ]]; then
	path_args=(-p "${install_path}")
fi

if [[ ${#upgrade_args[@]} -eq 0 ]]; then
	target="${install_path:-${HOME}/.ansible/collections}"
	missing=0
	while read -r name; do
		[[ -d "${target}/ansible_collections/${name//.//}" ]] || missing=1
	done < <(sed -n 's/^[[:space:]]*-[[:space:]]*name:[[:space:]]*\([A-Za-z0-9_.]*\)[[:space:]]*$/\1/p' "${requirements}")
	if [[ "${missing}" -eq 0 ]]; then
		echo "The collections of ${requirements} are in ${target} already"
		exit 0
	fi
fi

for attempt in 1 2 3; do
	if ansible-galaxy collection install ${upgrade_args[@]+"${upgrade_args[@]}"} \
		-r "${requirements}" ${path_args[@]+"${path_args[@]}"}; then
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
if ansible-galaxy collection install ${upgrade_args[@]+"${upgrade_args[@]}"} \
	--no-deps -r "${git_requirements}" ${path_args[@]+"${path_args[@]}"}; then
	echo "WARNING: the collections come from git (${git_requirements}), not from Galaxy" >&2
	exit 0
fi
echo "ERROR: the collections could not be installed from Galaxy or from git" >&2
exit 1
