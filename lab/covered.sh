#!/bin/sh
# For bugs that a passing test suite did not see: had the tests run the line?
. "$(dirname "$0")/common.sh"

# row NAME RESULT RAN
row() {
	printf '%-52s %-7s %s\n' "$1" "$2" "$3"
}

# python_case NAME REPO COMMIT PACKAGE FILE OLD NEW NEEDLE TEST-ARGS...
python_case() {
	title=$1 repo=$2 commit=$3 package=$4 file=$5 old=$6 new=$7 needle=$8
	shift 8
	fetch "$repo" "$commit" "covered-$repo"
	uv sync --locked -q --no-install-project --all-extras
	uv pip install -q pytest pytest-cov
	export PYTHONPATH="$PWD/src:$PWD"
	if [ "${1:-}" = @direct ]; then
		# The tests contract.sh calls direct: they skip HTTP.
		# shellcheck disable=SC2046  # a list of files
		set -- $(grep -l S3VectorsService tests/test_*.py | grep -v test_s3vectors_api)
	fi
	python3 "$LAB/plant.py" "$file" "$old" "$new"
	result=passes
	rm -f "$WORK/covered.json"
	uv run --no-sync pytest -q -p no:cacheprovider --cov="$package" \
		--cov-report="json:$WORK/covered.json" "$@" >"$WORK/covered.log" 2>&1 ||
		{ cat "$WORK/covered.log" >&2 && exit 1; }
	row "$title" $result "$(python3 "$LAB/covered.py" "$WORK/covered.json" "$file" "$needle")"
}

# go_case NAME FILE NEEDLE PACKAGE TEST-PATTERN: in the current module.
go_case() {
	go test -count=1 -run "$5" -coverprofile="$WORK/covered.out" "$4" >"$WORK/covered.log" 2>&1 ||
		{ cat "$WORK/covered.log" >&2 && exit 1; }
	row "$1" passes "$(python3 "$LAB/covered.py" "$WORK/covered.out" "$2" "$3")"
}

printf '%-52s %-7s %s\n' 'what the tests did not see' tests 'line run'

python_case 'lattice: the model the caller asked for is dropped' \
	lattice 329c1e10a5dab310620707ee5abeae798770b555 lattice src/lattice/polars_ext.py \
	'client.aembed(batches[index], model=model,' 'client.aembed(batches[index], model=None,' \
	'client.aembed(batches[index], model=None,'

python_case 'shiftline: events at one instant are not sorted' \
	shiftline 076e5ef1e0e2b79f3d9b83f4fd5bad2de65eee09 shiftline src/shiftline/engine.py \
	'sorted(batch, key=_sort_key)' 'batch' '_apply_instant(now, batch)' \
	--hypothesis-seed=0

python_case 's3-vectors: not found is answered with status 400' \
	s3-vectors-at-home 0a42ad815ee59529dda906784cedaa7abd048456 vectorstore vectorstore/s3vectors.py \
	'S3VectorsError("NotFoundException", message, 404)' 'S3VectorsError("NotFoundException", message, 400)' \
	'S3VectorsError("NotFoundException", message, 400)' \
	'@direct'

fetch sonarqube-go-client 7bb61980faad815a03d4c002160f449ec37e453d covered-sonarqube
python3 "$LAB/misread.py" api_webhooks_gen.go WebhooksCreateOptions Webhooks.Create secret secretKey
go_case 'sonarqube client: the webhook secret is not sent' \
	sonarqube/api_webhooks_gen.go 'path: "/api/webhooks/create"' ./sonarqube .

fetch nf-doctor 07c75af0b449d00a9b04534c5f2d9805b9b99d09 covered-nf-doctor
python3 "$LAB/plant.py" internal/explain/site.go 'len(f) < 13' 'len(f) < 9'
go_case 'nf-doctor: a short accounting line crashes it' \
	internal/explain/site.go 'len(f) < 9' ./internal/explain '^Test'

fetch data_structures bae8f35986b10bfc330a399397b5499789b4f552 covered-data_structures
cd capstone || exit 1
python3 "$LAB/plant.py" lockfree/stack.go 'if h.s.top.CompareAndSwap(top, n) {' 'if h.s.top.Store(n); true {'
go_case 'lockfree stack: two pushes can lose one' \
	lockfree/stack.go 'if h.s.top.Store(n); true {' ./lockfree \
	'FirstInFirstOut|LastInFirstOut|MatchesAMap|StopsEarly'

# Not planted: gated as it was before the security chapter's fixes.
fetch gated aa48575 covered-gated
go_case 'gated: a .tar.xz package is never looked at' \
	internal/watcher/watcher_common.go 'return strings.HasSuffix(strings.ToLower(path), ".tar.gz")' \
	./internal/watcher .
