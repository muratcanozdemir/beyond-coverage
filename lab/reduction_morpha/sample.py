"""Choose the faults. Usage: sample.py WORK

other.jsonl: 1500 of the faults held back for validation, chosen by a fixed seed.
targeted.jsonl: every fault in the source files behind the removed tests.
"""
import json
import pathlib
import random
import sys

from cov import lines

BEHIND = {"AbsSubtraction", "Addition", "Angular2Color", "AngularQFZ", "Average",
          "EuclideanDistanceFromRGBColor", "FlatSE", "GRankFilter", "GrayQFZ",
          "Hue2Distance", "LoadRAW", "Maximum", "Minimum", "Multiplication",
          "NonUniformHSY733", "NonUniformHSY744", "NonUniformHSY833", "Seg2Image",
          "Subtraction"}

work = pathlib.Path(sys.argv[1])
covered = lines(work / "coverage.db")
everything = {}
for family in ("selection", "other"):
    rows = [json.loads(line) for line in (work / f"{family}-all.jsonl").read_text().splitlines()]
    everything[family] = [dict(m, id=n) for n, m in enumerate(rows)]


def run_by_a_test(m):
    return set().union(*(covered.get((m["file"], i), set()) for i in range(m["line"], m["last"] + 1))) - {""}


other = [m for m in everything["other"] if run_by_a_test(m)]
other = sorted(random.Random(2).sample(other, 1500), key=lambda m: m["id"])
targeted = [dict(m, id=m["family"][0] + str(m["id"])) for family in everything.values()
            for m in family if pathlib.Path(m["file"]).stem in BEHIND]
for name, rows in (("other", other), ("targeted", targeted)):
    (work / f"{name}.jsonl").write_text("".join(json.dumps(m) + "\n" for m in rows))
