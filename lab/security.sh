#!/bin/sh
# Every format pip installs, put to gated's own file handling: before the first
# fix, after it, and after the second.
. "$(dirname "$0")/common.sh"
fetch gated aa48575fd0f322155d0e997deddd8f628bb51138 security

# judge COMMIT TITLE: run the test against gated's code as of COMMIT.
judge() {
	git fetch -q origin "$1"
	git checkout -q "$1"
	cp "$LAB/security_test.go" internal/watcher/
	echo "$2"
	if go test -count=1 -run '^TestEveryFormatPipInstallsIsJudged$' ./internal/watcher >"$WORK/security.log" 2>&1; then
		echo '  every format is looked at and named'
	elif grep -q -- '--- FAIL' "$WORK/security.log"; then
		sed -n 's/^ *security_test.go:[0-9]*: /  /p' "$WORK/security.log"
	else
		cat "$WORK/security.log" >&2
		exit 1
	fi
	rm internal/watcher/security_test.go
	echo
}

judge aa48575fd0f322155d0e997deddd8f628bb51138 'Before any fix:'
judge d5993f891e384f8b092a5d033ceb74916f023600 'After a fix that added the formats its author remembered:'
judge 1ac3ad63a53665d6da486fdb7cccc102e04c7de6 'After taking the list from pip:'

echo 'Where the daemon still allows a package without asking its policy:'
grep -o 'slog\.[A-Za-z]*("[^"]*\(allowing\|failing open\)"' cmd/gated/main.go |
	sed 's/.*("/  "/'
