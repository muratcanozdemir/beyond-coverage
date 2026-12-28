#!/bin/sh
# Does a smaller, cheaper suite for sonarqube-go-client notice as much?
. "$(dirname "$0")/common.sh"
fetch sonarqube-go-client 7bb61980faad815a03d4c002160f449ec37e453d reduction

# cost TITLE: what one run of the library's tests costs, coarsely, since the
# exact figures move from run to run.
cost() {
	go test -c -o "$WORK/reduction.test" ./sonarqube
	(cd sonarqube && strace -f -c -e trace=socket "$WORK/reduction.test" >/dev/null 2>"$WORK/reduction.strace")
	sockets=$(awk '$NF == "total" { print ($4 < 100 ? "under 100" : "about " int(($4 + 50) / 100) * 100) }' "$WORK/reduction.strace")
	slow=$(cd sonarqube && "$WORK/reduction.test" -test.v -test.run '^TestDoErrors$' |
		awk '/^--- PASS: TestDoErrors/ { gsub(/[()s]/, "", $4); print ($4 > 1 ? "over a second" : "under a second") }')
	echo "$1: $sockets sockets opened in one run; TestDoErrors takes $slow"
}

cost 'Before'
git apply "$LAB/reduction.patch"
cost 'After'
git apply -R "$LAB/reduction.patch"
echo
echo 'Lines in the test files the patch changes (added, removed):'
git apply --numstat "$LAB/reduction.patch" | awk '{ printf "  %-32s +%s -%s\n", $3, $1, $2 }'
echo
python3 "$LAB/reduction.py" "$LAB/reduction.patch"
