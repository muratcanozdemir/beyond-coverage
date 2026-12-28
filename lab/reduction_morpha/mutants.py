"""Planted faults for morpha, as byte-offset replacements.

Usage: mutants.py REPO OUTDIR
selection-all.jsonl: operators used to shortlist tests.
other-all.jsonl: operators used only to validate the patch.
"""
import ast
import json
import pathlib
import sys

CMP = {ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">", ast.Eq: "!=", ast.NotEq: "=="}
CMPSRC = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}
BIN = {ast.Add: "-", ast.Sub: "+", ast.Mult: "/", ast.Div: "*", ast.FloorDiv: "*", ast.Mod: "*"}
SWAPNAME = {"xdim": "ydim", "ydim": "xdim", "x": "y", "y": "x", "width": "height", "height": "width"}
TWIN = {"min": "max", "max": "min", "minimum": "maximum", "maximum": "minimum", "any": "all",
        "all": "any", "floor": "ceil", "ceil": "floor", "argmin": "argmax", "argmax": "argmin"}


def mutants(source):
    data = source.encode()
    starts = [0]
    for line in data.split(b"\n"):
        starts.append(starts[-1] + len(line) + 1)
    tree = ast.parse(source)
    skip = set()
    for node in ast.walk(tree):
        # Annotations and docstrings change nothing that a test could see.
        for field in ("annotation", "returns"):
            child = getattr(node, field, None)
            if child is not None:
                skip.update(map(id, ast.walk(child)))

    def span(node):
        return (starts[node.lineno - 1] + node.col_offset,
                starts[node.end_lineno - 1] + node.end_col_offset)

    def text(node):
        a, b = span(node)
        return data[a:b].decode()

    found = []

    def add(family, op, node, new):
        a, b = span(node)
        found.append(dict(family=family, op=op, start=a, end=b, new=new, line=node.lineno,
                          last=node.end_lineno, old=data[a:b].decode()))

    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in CMP:
            add("selection", "comparison", node,
                f"{text(node.left)} {CMP[type(node.ops[0])]} {text(node.comparators[0])}")
        elif isinstance(node, ast.BinOp) and type(node.op) in BIN:
            add("selection", "arithmetic", node,
                f"({text(node.left)}) {BIN[type(node.op)]} ({text(node.right)})")
        elif isinstance(node, ast.BoolOp):
            joiner = " or " if isinstance(node.op, ast.And) else " and "
            add("selection", "boolean operator", node, joiner.join(f"({text(v)})" for v in node.values))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            add("selection", "drop not", node, f"({text(node.operand)})")
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            add("selection", "number", node, repr(node.value + 1))
        elif isinstance(node, ast.Constant) and type(node.value) is bool:
            add("selection", "true/false", node, repr(not node.value))
        elif isinstance(node, (ast.AugAssign, ast.Raise)):
            add("selection", "delete statement", node, "pass")
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            add("selection", "delete call", node, "pass")
        elif isinstance(node, ast.Return) and node.value is not None and text(node.value) != "None":
            add("selection", "return None", node, "return None")
        elif isinstance(node, (ast.If, ast.While)):
            add("other", "condition negated", node.test, f"not ({text(node.test)})")
        elif isinstance(node, ast.Call):
            args = node.args
            if len(args) >= 2 and not any(isinstance(a, ast.Starred) for a in args[:2]) \
                    and text(args[0]) != text(args[1]):
                whole = text(node)
                base = span(node)[0]
                (a, b), (c, d) = span(args[0]), span(args[1])
                raw = whole.encode()
                new = raw[:a - base] + data[c:d] + raw[b - base:c - base] + data[a:b] + raw[d - base:]
                add("other", "arguments swapped", node, new.decode())
            if node.keywords and node.keywords[-1].arg:
                kept = [text(a) for a in args] + [text(k) for k in node.keywords[:-1]]
                add("other", "keyword argument dropped", node, f"{text(node.func)}({', '.join(kept)})")
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in SWAPNAME:
            add("other", "axis confused", node, SWAPNAME[node.id])
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in TWIN:
            add("other", "opposite function", node, TWIN[node.id])
        elif isinstance(node, ast.Attribute) and node.attr in TWIN:
            add("other", "opposite function", node, f"{text(node.value)}.{TWIN[node.attr]}")
        elif isinstance(node, ast.Attribute) and node.attr in ("xdim", "ydim"):
            add("other", "axis confused", node, f"{text(node.value)}.{SWAPNAME[node.attr]}")
        elif isinstance(node, ast.Continue):
            add("other", "continue to break", node, "break")
        elif isinstance(node, ast.Break):
            add("other", "break to continue", node, "continue")
        elif isinstance(node, ast.Slice) and node.lower is not None:
            add("other", "slice start moved", node.lower, f"({text(node.lower)}) + 1")
    valid = []
    for m in found:
        try:
            compile(data[:m["start"]] + m["new"].encode() + data[m["end"]:], "<m>", "exec")
        except (SyntaxError, ValueError):
            continue
        valid.append(m)
    return valid


def main(repo, out):
    rows = []
    for path in sorted((repo / "morpha").rglob("*.py")):
        rel = str(path.relative_to(repo))
        rows += [dict(m, file=rel) for m in mutants(path.read_text())]
    for family in ("selection", "other"):
        chosen = [m for m in rows if m["family"] == family]
        (out / f"{family}-all.jsonl").write_text("".join(json.dumps(m) + "\n" for m in chosen))
        print(family, len(chosen))


main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
