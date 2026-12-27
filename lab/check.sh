#!/bin/sh
# Run experiments again and fail if one no longer prints what the book shows.
#   lab/check.sh coverage mutation
set -eu
cd "$(dirname "$0")"
status=0
for name in "$@"; do
	sh "$name.sh" >"${TMPDIR:-/tmp}/$name.now"
	diff -u "out/$name.txt" "${TMPDIR:-/tmp}/$name.now" || status=1
done
exit $status
