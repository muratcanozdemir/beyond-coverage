"""Every fault the old suite notices: does the new one notice it too?

Usage: validate.py WORK PATCH. WORK holds the clones repo/ and after/, the
coverage database and the two sets of faults. A fault noticed by a test in an
unedited file is still noticed; the rest run again with the new suite.
"""
import json
import pathlib
import subprocess
import sys

work = pathlib.Path(sys.argv[1])
patch = sys.argv[2]
here = pathlib.Path(__file__).resolve().parent
edited = set(subprocess.run(["grep", "-oP", r"^\+\+\+ b/\K\S+", patch],
                            capture_output=True, text=True, check=True).stdout.split())


def matrix(suite, faults, out):
    subprocess.run([sys.executable, "-B", here / "matrix.py", work, work / suite,
                    work / faults, work / out, work / "coverage.db"], check=True)
    return {r["id"]: r for r in map(json.loads, (work / out).read_text().splitlines())}


for name, label in (("other", "Held back"), ("targeted", "Behind the removed tests")):
    before = matrix("repo", f"{name}.jsonl", f"{name}-before.jsonl")
    risk = {
        i for i, r in before.items()
        if r["status"] == "killed"
        and all(t.split("::")[0] in edited or t.startswith("<") for t in r["tests"])
    }
    (work / f"{name}-risk.jsonl").write_text("".join(
        line + "\n" for line in (work / f"{name}.jsonl").read_text().splitlines()
        if json.loads(line)["id"] in risk))
    after = matrix("after", f"{name}-risk.jsonl", f"{name}-after.jsonl")
    lost = sorted((i for i in risk if after[i]["status"] != "killed"), key=str)
    killed = sum(r["status"] == "killed" for r in before.values())
    print(f"{label}: {len(before)} planted faults")
    print(f"  the old suite notices {killed}")
    print(f"  noticed before and not after: {len(lost)}", *lost, flush=True)
