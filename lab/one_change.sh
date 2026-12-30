#!/bin/sh
# Ten real bugs in pypa/packaging: which technique catches each one on the code
# from before its fix? Slow (about half an hour). JOBS sets the parallel runs.
. "$(dirname "$0")/common.sh"
lab="$LAB/one_change"
w="$WORK/one_change"
bugs='16f5587 9b97201 e7f0351 0a85b41 d8e08df 4d7875f 189a76d cf2cdf0 08bb047 2d873eb'
head=914ad35
export PYTHONDONTWRITEBYTECODE=1

rm -rf "$w"
mkdir -p "$w/runs" "$w/mut"
git clone -q https://github.com/pypa/packaging "$w/repo"
uv venv -q --python 3.14.7 "$w/venv"
VIRTUAL_ENV="$w/venv" uv pip install -q coverage==7.18.1 hypothesis==6.179.0 \
	mutmut==3.10.0 packaging==26.4 pip==26.3.1 poetry-core==2.5.0 pretend==1.0.9 \
	pytest==9.2.0 tomli_w==1.2.0
python="$w/venv/bin/python"

tree() { # tree COMMIT DIR
	mkdir -p "$2"
	git -C "$w/repo" archive "$1" | tar -x -C "$2"
}

# The written tests, on the code before and after each fix, and on today's.
tree "$head" "$w/at/head"
for bug in $bugs; do
	tree "$bug^" "$w/at/$bug-before"
	tree "$bug" "$w/at/$bug-after"
done
# The inner script's variables are for the shell that xargs starts.
# shellcheck disable=SC2016
for side in head $(for bug in $bugs; do echo "$bug-before $bug-after"; done); do
	for kind in properties metamorphic differential fuzzing; do
		echo "$side $kind"
	done
done | W="$w" LABDIR="$lab" xargs -P "${JOBS:-4}" -n 2 sh -c '
	cd "$W/runs" && timeout 300 "$W/venv/bin/python" -B "$LABDIR/run.py" \
		"$W/at/$1/src" "$LABDIR/test_$2.py" "$W/runs/$1.$2.xml" >"$1.$2.log" 2>&1
	test $? -le 1' _

for bug in $bugs; do
	# The project's own tests as they were, with coverage.
	base="$w/at/$bug-before"
	(cd "$base" && PYTHONPATH="$base/src" "$python" -m coverage run --branch \
		--source="$base/src/packaging" -m pytest -q -p no:cacheprovider \
		-W ignore::pytest.PytestRemovedIn10Warning >"$w/runs/$bug.existing.log" 2>&1) || true
	(cd "$base" && "$python" -m coverage json -q --fail-under=0 -o "$w/runs/$bug.cov.json")

	# Mutants, only in the functions that hold a line the fix changed.
	tree "$bug^" "$w/mut/$bug"
	"$python" -I "$lab/mutants.py" "$w/repo" "$bug" "$w/mut/$bug" >"$w/mut/$bug.patterns"
	[ -s "$w/mut/$bug.patterns" ] || continue
	(
		cd "$w/mut/$bug" || exit
		set -f
		# shellcheck disable=SC2046
		"$w/venv/bin/mutmut" run --max-children "${JOBS:-4}" $(cat "../$bug.patterns") \
			>"../$bug.log" 2>&1 || { tail -n 20 "../$bug.log"; exit 1; }
		"$w/venv/bin/mutmut" results --all true >"../$bug.results"
	)
done

# shellcheck disable=SC2086
"$python" -I "$lab/report.py" "$lab" "$w" "$head" $bugs
