"""One row per bug, then what is behind the rows."""

import ast
import json
import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import changed_lines  # noqa: E402

lab, work = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
head, bugs = sys.argv[3], sys.argv[4:]
repo, python = str(work / "repo"), str(work / "venv/bin/python")
KINDS = ["properties", "metamorphic", "differential", "fuzzing"]
BOUNDARY = "test_specifier_matches_reference_near_the_boundary"


def failures(side, kind):
    """Failing tests of one run, with their messages, and every test that passed."""
    bad, good = {}, set()
    for case in ET.parse(work / f"runs/{side}.{kind}.xml").iter("testcase"):
        fault = case.find("failure")
        if fault is None:
            fault = case.find("error")
        if fault is not None:
            bad[case.get("name")] = fault.get("message", "")
        elif case.find("skipped") is None:
            good.add(case.get("name"))
    return bad, good


def shows(bug, side):
    probe = [python, "-B", str(lab / "probe.py"), str(work / f"at/{bug}-{side}/src"), bug]
    return subprocess.run(probe, capture_output=True, text=True).stdout.strip()


def existing(bug):
    summary = (work / f"runs/{bug}.existing.log").read_text().strip().splitlines()[-1]
    return "passed" if re.match(r"\d+ passed", summary) and "failed" not in summary else "FAILED"


def not_run(bug):
    """Changed lines that the project's own tests never ran."""
    files = json.loads((work / f"runs/{bug}.cov.json").read_text())["files"]
    count = 0
    for path, lines in changed_lines(repo, bug).items():
        missing = next(v["missing_lines"] for k, v in files.items() if k.endswith(path))
        count += len(lines & set(missing))
    return count


def mutation(bug):
    """(survivors on changed lines, other survivors, mutants, the first kind)."""
    results = work / f"mut/{bug}.results"
    if not results.exists():
        return None
    checked = re.findall(r"^\s*(\S+): (?!not checked)(.+)$", results.read_text(), re.M)
    changed, on, off = changed_lines(repo, bug), [], 0
    for name, status in checked:
        if status != "survived":
            continue
        tree = work / f"mut/{bug}"
        shown = subprocess.run(
            [str(work / "venv/bin/mutmut"), "show", name],
            cwd=tree, capture_output=True, text=True, check=True,
        ).stdout
        path = re.search(r"^--- (\S+)", shown, re.M)[1]
        parts = name.rsplit("__mutmut_", 1)[0].split(".x", 1)[1]
        owner, function = parts.split("ǁ")[1:3] if "ǁ" in parts else (None, parts[1:])
        body = ast.parse((tree / path).read_text()).body
        if owner:
            body = next(n for n in body if isinstance(n, ast.ClassDef) and n.name == owner).body
        start = next(n for n in body if isinstance(n, ast.FunctionDef) and n.name == function).lineno
        row, hit, before, after = None, set(), [], []
        for line in shown.splitlines():
            hunk = re.match(r"@@ -(\d+)", line)
            if hunk:
                row = int(hunk[1])
            elif row is None:
                continue
            elif line.startswith("-"):
                hit.add(start + row - 1)
                before.append(line[1:].strip())
                row += 1
            elif line.startswith("+"):
                after.append(line[1:].strip())
            else:
                row += 1
        if hit & changed[path]:
            on.append((before, after))
        else:
            off += 1
    return on, off, len(checked)


table, caught, survivors = [], [], {}
for bug in bugs:
    assert (shows(bug, "before"), shows(bug, "after")) in [("True", "False")], bug
    cells = [bug, existing(bug), str(not_run(bug))]
    for kind in KINDS:
        before, _ = failures(f"{bug}-before", kind)
        _, passed = failures(f"{bug}-after", kind)
        names = sorted(set(before) & passed)
        cells.append("caught" if names else "-")
        caught += [f"  {bug}  {kind:12}  {name}" for name in names]
    found = mutation(bug)
    if found is None:
        cells.append("no mutant")
    else:
        survivors[bug] = found[0]
        cells.append(f"{len(found[0])} + {found[1]} of {found[2]}")
    table.append(cells)

header = ["bug", "own tests", "lines not run", *KINDS, "survivors"]
widths = [max(len(row[i]) for row in [header, *table]) for i in range(len(header))]
for row in [header, *table]:
    print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())
print("survivors: on lines the fix changed + elsewhere, of the mutants made")

print("\nTests that fail before a fix and pass after it:")
print("\n".join(caught))

print(f"\n{BOUNDARY}, 16f5587:")
for side in ("before", "after"):
    message = failures(f"16f5587-{side}", "differential")[0].get(BOUNDARY, "")
    pair = re.search(r"\('[^']*', '[^']*'\)", message)
    print(f"  {side:6} the fix, fails on {pair[0] if pair else 'nothing'}")

for bug in ("08bb047", "cf2cdf0"):
    print(f"\nSurvivors on changed lines, {bug}:")
    for before, after in survivors[bug]:
        print(f"  - {' '.join(before)}\n  + {' '.join(after)}")

print(f"\nThe written tests on the code of {head}:")
for kind in KINDS:
    bad, good = failures("head", kind)
    print(f"  {kind:12}  {len(good)} passed, {len(bad)} failed")
    for name in sorted(bad):
        print(f"    {name}")
