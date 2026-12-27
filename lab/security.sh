#!/bin/sh
# Try to get a bad package past a package gate's policy.
. "$(dirname "$0")/common.sh"
fetch gated aa48575fd0f322155d0e997deddd8f628bb51138 security

cp "$LAB/security_test.go" internal/policy/beyond_coverage_test.go

# attack POLICY_DIR
attack() {
	POLICY_DIR=$1 go test -count=1 -v -run 'TestBeyondCoverage$' ./internal/policy/ >"$WORK/security.log" 2>&1 ||
		{ cat "$WORK/security.log" >&2; exit 1; }
	sed -n 's/^RESULT //p' "$WORK/security.log"
}

echo 'The policy as it ships:'
attack "$PWD/policy"

printf '\nThe same, with require_clean_scan turned on:\n'
rm -rf "$WORK/strict" && cp -r policy "$WORK/strict"
python3 "$LAB/plant.py" "$WORK/strict/data.json" '"require_clean_scan": false' '"require_clean_scan": true'
attack "$WORK/strict" | grep 'scanner failed'

printf '\nWhere the daemon allows a package without asking the policy:\n'
grep -o 'slog\.[A-Za-z]*("[^"]*\(allowing\|failing open\)[^"]*"' cmd/gated/main.go | sed 's/^[^"]*//'
