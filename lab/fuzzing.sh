#!/bin/sh
# Plant bugs in nf-doctor's parsers: do its tests notice, and does fuzzing?
. "$(dirname "$0")/common.sh"
fetch nf-doctor 07c75af0b449d00a9b04534c5f2d9805b9b99d09 fuzzing
# A cache of its own: inputs that an earlier run found would be replayed.
export GOCACHE="$WORK/fuzzing-gocache"
rm -rf "$GOCACHE"

# run GO-TEST-ARGS...: "fails" or "passes".
run() {
	if go test "$@" ./internal/explain/ >"$WORK/fuzzing.log" 2>&1; then
		echo passes
	elif grep -q -- '--- FAIL' "$WORK/fuzzing.log"; then
		echo fails
	else
		cat "$WORK/fuzzing.log" >&2
		exit 1
	fi
}

# fuzz TARGET: run one fuzz target for a while.
fuzz() {
	run -run '^$' -fuzz "^$1\$" -fuzztime "${FUZZTIME:-60s}" -parallel 4
}

# try NAME FILE TARGET OLD NEW
try() {
	python3 "$LAB/plant.py" "internal/explain/$2" "$4" "$5"
	tests=$(run -run '^Test')
	theirs=$(fuzz "$3")
	lines=-
	if [ "$3" = FuzzParseLog ]; then
		cp "$LAB/lines_fuzz_test.go" internal/explain/
		lines=$(fuzz FuzzParseLogLines)
	fi
	printf '%-44s %-7s %-9s %s\n' "$1" "$tests" "$theirs" "$lines"
	git checkout -q internal
	git clean -qfd internal
}

printf '%-44s %-7s %-9s %s\n' 'planted bug' tests fuzzing 'line seeds'
try 'no bug, log parser' parse.go FuzzParseLog 'func parseLog(' 'func parseLog('
try 'no bug, job accounting parser' site.go FuzzSiteRows 'func siteRows(' 'func siteRows('
try 'a resubmission with no retry before it' parse.go FuzzParseLog \
	'len(queue) > 0' 'len(queue) >= 0'
try 'an error on the last line of the log' parse.go FuzzParseLog \
	'if i+1 < len(lines) {' 'if i < len(lines) {'
try 'a short accounting line' site.go FuzzSiteRows \
	'len(f) < 13' 'len(f) < 9'
try 'a job listed twice is counted twice' site.go FuzzSiteRows \
	'!ok || seen[f[0]]' '!ok'
try 'cached tasks are not counted' parse.go FuzzParseLog \
	'log.cached++' 'log.cached += 0'
try 'only the last rejection is kept' parse.go FuzzParseLog \
	'log.rejected = append(log.rejected, msg)' 'log.rejected = []string{msg}'

# The same crash, after one more seed: a line of the shape the parser looks for,
# which no test log contains.
python3 "$LAB/plant.py" internal/explain/parse.go 'len(queue) > 0' 'len(queue) >= 0'
python3 "$LAB/plant.py" internal/explain/fuzz_test.go 'f.Add("")
	f.Fuzz(func(_ *testing.T, text string) {' 'f.Add("")
	f.Add("[c1/40fd24] Re-submitted process > T (a)")
	f.Fuzz(func(_ *testing.T, text string) {'
echo
echo "a resubmission with no retry, one seed added: fuzzing $(fuzz FuzzParseLog)"
