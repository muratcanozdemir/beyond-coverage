#!/bin/sh
# Which relations between two runs of shiftline hold, and which bugs break them?
. "$(dirname "$0")/common.sh"
fetch shiftline 076e5ef1e0e2b79f3d9b83f4fd5bad2de65eee09 metamorphic
uv sync --locked -q --no-install-project
export PYTHONPATH="$PWD/src:$PWD/tests:$LAB"

# run RELATION: "holds" or "breaks".
run() {
	status=0
	uv run --no-sync pytest -q -p no:cacheprovider --hypothesis-seed=0 \
		--rootdir="$LAB" "$LAB/metamorphic_test.py::test_$1" >/dev/null 2>&1 || status=$?
	case $status in
	0) echo holds ;;
	1) echo breaks ;;
	*) echo "error $status" ;;
	esac
}

# try NAME OLD NEW
try() {
	python3 "$LAB/plant.py" src/shiftline/engine.py "$2" "$3"
	printf '%-42s %-6s %-7s %-5s %-10s %-8s %s\n' "$1" \
		"$(run shifting_time_shifts_the_segments)" \
		"$(run repeating_events_changes_nothing)" \
		"$(run swapping_the_two_couriers_swaps_their_segments)" \
		"$(run an_unrelated_order_changes_nothing_else)" \
		"$(run order_within_an_instant_does_not_matter)" \
		"$(run an_impostor_changes_nothing)"
	git checkout -q src
}

printf '%-42s %-6s %-7s %-5s %-10s %-8s %s\n' 'planted bug' shift repeat swap unrelated reorder impostor
. "$LAB/shiftline_bugs.sh"
