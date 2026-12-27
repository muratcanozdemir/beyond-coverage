#!/bin/sh
# Plant concurrency bugs in lock-free structures: which kind of test sees them, how often?
. "$(dirname "$0")/common.sh"
fetch data_structures bae8f35986b10bfc330a399397b5499789b4f552 concurrency
cd capstone || exit 1

runs=${RUNS:-10}
# The tests that use one goroutine.
one='FirstInFirstOut|LastInFirstOut|MatchesAMap|StopsEarly'

# count BINARY ARGS...: in how many of the runs does the test binary fail?
count() {
	failed=0
	i=0
	while [ $i -lt "$runs" ]; do
		"$@" -test.timeout 5s >"$WORK/concurrency.log" 2>&1 || failed=$((failed + 1))
		i=$((i + 1))
	done
	echo "$failed/$runs"
}

# try NAME FILE OLD NEW
try() {
	python3 "$LAB/plant.py" "lockfree/$2" "$3" "$4"
	go test -c -o "$WORK/plain.test" ./lockfree
	go test -c -race -o "$WORK/race.test" ./lockfree
	printf '%-46s %-7s %-7s %s\n' "$1" \
		"$(cd lockfree && count "$WORK/plain.test" -test.run "$one")" \
		"$(cd lockfree && count "$WORK/plain.test")" \
		"$(cd lockfree && count "$WORK/race.test")"
	git checkout -q lockfree
}

printf '%-46s %-7s %-7s %s\n' 'planted bug' one all race
try 'no bug' stack.go 'func NewStack' 'func NewStack'
try 'push stores the top without comparing' stack.go \
	'if h.s.top.CompareAndSwap(top, n) {' 'if h.s.top.Store(n); true {'
try 'pop does not protect the node it reads' stack.go \
	'top := h.Protect(0, &h.s.top)' 'top := h.s.top.Load()'
try 'pop reads the value after giving the node back' stack.go \
	'v = top.value
			h.Clear(0)
			h.Retire(top)' 'h.Clear(0)
			h.Retire(top)
			v = top.value'
try 'the size is read, then written' skiplist.go \
	'l.size.Add(1)' 'l.size.Store(l.size.Load() + 1)'
try 'enqueue links its node without comparing' queue.go \
	'if tail.next.CompareAndSwap(nil, n) {' 'if tail.next.Store(n); true {'
try 'enqueue does not help a slow enqueuer' queue.go \
	'h.q.tail.CompareAndSwap(tail, next)
			continue
		}
		if tail.next' 'continue
		}
		if tail.next'
