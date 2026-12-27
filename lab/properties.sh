#!/bin/sh
# Plant bugs in shiftline and see which tests notice: examples or properties.
. "$(dirname "$0")/common.sh"
fetch shiftline 076e5ef1e0e2b79f3d9b83f4fd5bad2de65eee09 properties
uv sync --locked -q --no-install-project
export PYTHONPATH="$PWD/src:$PWD/tests:$LAB"

# run SEED TEST-ARGS...: succeeds if the tests fail, that is, notice something.
run() {
	seed=$1
	shift
	status=0
	uv run --no-sync pytest -q -x -p no:cacheprovider --hypothesis-seed="$seed" "$@" >/dev/null 2>&1 || status=$?
	rm -rf .hypothesis
	[ $status -le 1 ] || { echo "pytest exited $status" >&2 && exit 1; }
	[ $status -eq 1 ]
}

# A property draws different inputs under each seed: count the seeds that catch.
seeds() {
	caught=0
	for seed in 0 1 2 3 4 5 6 7 8 9; do
		if run $seed "$@"; then caught=$((caught + 1)); fi
	done
	echo "$caught/10"
}

# try NAME OLD NEW
try() {
	python3 "$LAB/plant.py" src/shiftline/engine.py "$2" "$3"
	examples=passes
	if run 0 tests --ignore=tests/test_properties.py; then examples=fails; fi
	printf '%-42s %-9s %-11s %s\n' "$1" "$examples" \
		"$(seeds tests/test_properties.py)" \
		"$(seeds "$LAB/lifecycle_test.py" --rootdir="$LAB")"
	git checkout -q src
}

uv run --no-sync python "$LAB/applied.py"
echo
printf '%-42s %-9s %-11s %s\n' 'planted bug' examples properties lifecycles
. "$LAB/shiftline_bugs.sh"
