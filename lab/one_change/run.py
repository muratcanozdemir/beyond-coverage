"""Run one test file against the packaging found in a given source directory."""

import sys

source, tests, report = sys.argv[1:4]
sys.path.insert(0, source)

import packaging  # noqa: E402
import pytest  # noqa: E402

assert packaging.__file__.startswith(source), packaging.__file__
options = ["-q", "-p", "no:cacheprovider", "--rootdir=.", f"--junitxml={report}"]
sys.exit(pytest.main([*options, tests]))
