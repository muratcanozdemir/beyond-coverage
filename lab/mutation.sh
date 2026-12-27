#!/bin/sh
# How many small changes to lattice do its tests notice?
. "$(dirname "$0")/common.sh"
fetch lattice 329c1e10a5dab310620707ee5abeae798770b555 mutation
uv sync --locked -q --no-install-project
uv pip install -q mutmut==3.10.0

# "spawn" gives every mutant a fresh process. The default forks, and a forked
# copy of a process with threads (Polars has them) can deadlock.
cat >>pyproject.toml <<'TOML'

[tool.mutmut]
source_paths = ["src/lattice"]
also_copy = ["tests", "examples", "docs", "README.md"]
process_isolation = "spawn"
TOML

.venv/bin/mutmut run --max-children "${JOBS:-4}" >mutmut.log 2>&1 || { tail -n 40 mutmut.log; exit 1; }
.venv/bin/mutmut results --all true >results.txt
python3 "$LAB/summarise.py" results.txt
