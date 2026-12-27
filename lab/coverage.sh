#!/bin/sh
# What lattice's tests execute, and whether that depends on what they assert.
. "$(dirname "$0")/common.sh"
fetch lattice 329c1e10a5dab310620707ee5abeae798770b555 coverage
uv sync --locked -q --no-install-project
export PYTHONPATH="$PWD/src"

# Timings and the Python patch version differ between machines.
run() {
	uv run --no-sync pytest -q -p no:cacheprovider |
		sed -n -e '/^Name /,/complete coverage/p' -e 's/ in [0-9.]*s.*$//p'
}

echo '$ pytest'
run
echo
echo '$ python strip_asserts.py tests && pytest'
uv run --no-sync python "$LAB/strip_asserts.py" tests
run
