#!/bin/sh
# Plant bugs in shiftline and see which tests notice: examples or properties.
. "$(dirname "$0")/common.sh"
fetch shiftline 076e5ef1e0e2b79f3d9b83f4fd5bad2de65eee09 properties
uv sync --locked -q --no-install-project
export PYTHONPATH="$PWD/src:$PWD/tests:$LAB"

# run TEST-ARGS...: "fails" if the tests notice something, "passes" if not.
run() {
	status=0
	uv run --no-sync pytest -q -p no:cacheprovider --hypothesis-seed=0 "$@" >/dev/null 2>&1 || status=$?
	rm -rf .hypothesis
	case $status in
	0) echo passes ;;
	1) echo fails ;;
	*) echo "error $status" ;;
	esac
}

# try NAME OLD NEW
try() {
	python3 "$LAB/plant.py" src/shiftline/engine.py "$2" "$3"
	printf '%-42s %-9s %-11s %s\n' "$1" \
		"$(run tests --ignore=tests/test_properties.py)" \
		"$(run tests/test_properties.py)" \
		"$(run "$LAB/lifecycle_test.py" --rootdir="$LAB")"
	git checkout -q src
}

uv run --no-sync python "$LAB/applied.py"
echo
printf '%-42s %-9s %-11s %s\n' 'planted bug' examples properties lifecycles
. "$LAB/shiftline_bugs.sh"
