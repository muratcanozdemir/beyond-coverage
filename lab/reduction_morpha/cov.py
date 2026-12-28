"""line -> tests that execute it, from the per-test coverage database."""
import collections
import sqlite3


def lines(db):
    db = sqlite3.connect(db)
    files = {i: p[p.rindex("/morpha/") + 1 :] for i, p in db.execute("select id, path from file")}
    names = {i: c.rsplit("|", 1)[0] for i, c in db.execute("select id, context from context")}
    found = collections.defaultdict(set)
    for file, context, bits in db.execute("select file_id, context_id, numbits from line_bits"):
        for byte, value in enumerate(bits):
            for bit in range(8):
                if value >> bit & 1:
                    found[files[file], byte * 8 + bit].add(names[context])
    return found
