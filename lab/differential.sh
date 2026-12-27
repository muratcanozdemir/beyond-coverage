#!/bin/sh
# Where does morpha disagree with SciPy and scikit-image, and why?
. "$(dirname "$0")/common.sh"
fetch morpha 49c5f48723044b72c24b6cc0f05aa397d2a45f33 differential
uv sync --locked -q --no-install-project --group test
# morpha's pure-Python operators: the compiled kernels are not built here.
export PYTHONPATH="$PWD" MORPHA_PURE_PYTHON=1
uv run --no-sync python "$LAB/differential.py"
