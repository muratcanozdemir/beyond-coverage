#!/bin/sh
# Does morpha's reduced suite still notice what the old one did?
# Slow (about an hour on four cores), so `make outputs` leaves it out. JOBS sets
# the workers.
. "$(dirname "$0")/common.sh"
patch="$LAB/reduction_morpha/reduction.patch"
export MORPHA_PURE_PYTHON=1
fetch morpha d3e50ae79899a5b4350df41cc6fdb77f575d03ca reduction_morpha/repo
git apply --check "$patch"
uv sync --locked -q --no-install-project --group test
python="$PWD/.venv/bin/python"
out="$WORK/reduction_morpha"
git clone -q . ../after
git -C ../after apply "$patch"

# Which tests run which line. The default tracer credits a line to one test only.
COVERAGE_CORE=ctrace PYTHONPATH="$PWD" "$python" -m pytest -q -p no:cacheprovider \
	--basetemp="$out/tmp" --cov=morpha --cov-context=test --cov-report= >"$out/coverage.log"
mv .coverage "$out/coverage.db"
"$python" -B "$LAB/reduction_morpha/mutants.py" . "$out" >/dev/null
"$python" -B "$LAB/reduction_morpha/sample.py" "$out"

echo 'Lines changed in the tests (added, removed):'
git apply --numstat "$patch" | awk '{a += $1; d += $2} END {printf "  %d files  +%d -%d\n", NR, a, d}'
echo
"$python" -B "$LAB/reduction_morpha/validate.py" "$out" "$patch"
