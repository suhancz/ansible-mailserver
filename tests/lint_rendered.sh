#!/usr/bin/env bash
# Lints the rendered templates with the linters of the code base: shellcheck
# and shfmt for shell files. Fails when any linter finds anything.
set -u

rendered_dir="${1:?usage: lint_rendered.sh RENDERED_DIR}"
failed=0

run_linter() {
	echo "##### $*"
	"$@" || failed=1
}

for script in "${rendered_dir}"/*.sh; do
	run_linter shellcheck "${script}"
	run_linter shfmt --diff "${script}"
done

echo "##### rendered lint: failed=${failed}"
exit "${failed}"
