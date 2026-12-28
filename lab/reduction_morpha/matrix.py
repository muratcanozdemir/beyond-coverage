"""Which tests fail for which mutant. Only tests that execute the changed line run.

Usage: matrix.py WORK SUITE MUTANTS OUT COVERAGE_DB
SUITE: a clean copy of the repo whose tests are used. JOBS sets the workers.
"""
import json
import os
import pathlib
import queue
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from cov import lines

work, suite, mutants, out, db = map(pathlib.Path, sys.argv[1:6])
HERE = pathlib.Path(__file__).resolve().parent
WORKERS = int(os.environ.get("JOBS", "4"))
covered = lines(db)
slots = queue.Queue()
for n in range(WORKERS):
    slot = work / "slots" / str(n)
    shutil.rmtree(slot, ignore_errors=True)
    shutil.copytree(suite, slot, ignore=shutil.ignore_patterns(".venv", "target", "site", ".git", ".cache", "__pycache__", "*.so"))
    slots.put(slot)


def run(slot, tests):
    log, sel = slot / "log", slot / "sel"
    log.write_text("")
    sel.write_text("\n".join(sorted(tests)))
    files = sorted({t.split("::")[0] for t in tests if (slot / t.split("::")[0]).exists()})
    env = dict(os.environ, PYTHONPATH=f"{slot}:{HERE}", SEL=str(sel), LOG=str(log),
               MORPHA_PURE_PYTHON="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    try:
        code = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "sel", "-p", "no:cacheprovider",
                               "-o", "addopts=", "--continue-on-collection-errors", "--basetemp=/tmp/bt-" + slot.name, *files],
                              cwd=slot, env=env, capture_output=True, timeout=300).returncode
    except subprocess.TimeoutExpired:
        code = -1
    text = log.read_text().splitlines()
    failed = {line[5:] for line in text if line.startswith("FAIL ")}
    if "END" not in text:  # crashed or hung: blame the test that was running
        started = [line[4:] for line in text if line.startswith("RUN ")]
        failed.add(started[-1] if started else f"<no test ran, exit {code}>")
    elif code not in (0, 1, 2, 5) and not failed:
        failed.add(f"<pytest exit {code}>")
    return sorted(failed), "HUNG" in text or code == -1


def job(number, m):
    tests = set().union(*(covered.get((m["file"], i), set()) for i in range(m["line"], m["last"] + 1))) - {""}
    if not tests:
        return dict(id=number, status="uncovered", tests=[])
    slot = slots.get()
    path = slot / m["file"]
    source = path.read_bytes()
    try:
        path.write_bytes(source[: m["start"]] + m["new"].encode() + source[m["end"] :])
        failed, hung = run(slot, tests)
    finally:
        path.write_bytes(source)
        slots.put(slot)
    return dict(id=number, status="killed" if failed else "survived", ran=len(tests), tests=failed, hung=hung)


rows = [json.loads(line) for line in mutants.read_text().splitlines()]
done = set()
if out.exists():
    done = {json.loads(line)["id"] for line in out.read_text().splitlines()}
with ThreadPoolExecutor(WORKERS) as pool, out.open("a") as sink:
    futures = [pool.submit(job, m["id"], m) for m in rows if m["id"] not in done]
    for count, future in enumerate(as_completed(futures), 1):
        sink.write(json.dumps(future.result()) + "\n")
        sink.flush()
        if count % 250 == 0:
            print(count, "of", len(futures), file=sys.stderr, flush=True)
shutil.rmtree(work / "slots")
print("done", len(rows), file=sys.stderr)
