"""Which lines of src/ a fix changed, numbered as they were before it."""

import re
import subprocess


def changed_lines(repo, fix):
    diff = subprocess.run(
        ["git", "-C", repo, "diff", "-U0", f"{fix}^", fix, "--", "src"],
        capture_output=True, text=True, check=True,
    ).stdout
    path, lines = None, {}
    for line in diff.splitlines():
        if line.startswith("--- a/"):
            path = line[6:]
        hunk = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
        if hunk:
            start, count = int(hunk[1]), int(hunk[2] or 1)
            lines.setdefault(path, set()).update(range(start, start + count) if count else [start])
    return lines
