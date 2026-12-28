"""Was the line with NEEDLE in it run?

Usage: covered.py REPORT SOURCE NEEDLE

REPORT is coverage.py's JSON report or a Go cover profile.
"""

import json
import pathlib
import sys

report, source, needle = sys.argv[1:]
lines = pathlib.Path(source).read_text().splitlines()
found = [n for n, line in enumerate(lines, 1) if needle in line]
if len(found) != 1:
    sys.exit(f"{source}: expected {needle!r} on one line, found {len(found)}")
line = found[0]

text = pathlib.Path(report).read_text()
if text.startswith("mode:"):
    # path/file.go:startLine.col,endLine.col statements count
    ran = False
    for row in text.splitlines()[1:]:
        where, _, count = row.rsplit(" ", 2)
        name, span = where.rsplit(":", 1)
        start, end = (int(part.split(".")[0]) for part in span.split(","))
        if name.endswith(source) and start <= line <= end and int(count):
            ran = True
else:
    ran = line in json.loads(text)["files"][source]["executed_lines"]
print("yes" if ran else "no")
