"""Plant one bug: replace a piece of a file that occurs exactly once.

Usage: plant.py FILE OLD NEW
"""

import pathlib
import sys

path, old, new = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
text = path.read_text()
if text.count(old) != 1:
    sys.exit(f"{path}: expected {old!r} once, found it {text.count(old)} times")
path.write_text(text.replace(old, new))
