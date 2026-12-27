"""Summarise `mutmut results --all true`: totals by module, then the survivors."""

import collections
import pathlib
import re
import sys

# A timed-out mutant also made the tests fail to pass. It is counted with the
# killed ones, because which of the two it is can depend on the machine.
CAUGHT = {"killed", "timeout"}

modules = collections.defaultdict(collections.Counter)
survivors = []
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
    name, _, status = line.strip().rpartition(": ")
    if not name:
        continue
    module = re.match(r"(.*?)\.x", name).group(1)
    modules[module]["caught" if status in CAUGHT else status] += 1
    if status not in CAUGHT:
        survivors.append(f"{name}  ({status})")

total = collections.Counter()
print(f"{'module':<20}{'mutants':>8}{'caught':>8}{'survived':>10}{'other':>7}")
for module, counts in sorted(modules.items()) + [("total", total)]:
    if module != "total":
        total.update(counts)
    n = sum(counts.values())
    other = n - counts["caught"] - counts["survived"]
    print(f"{module:<20}{n:>8}{counts['caught']:>8}{counts['survived']:>10}{other:>7}")
print()
print("\n".join(sorted(survivors)))
