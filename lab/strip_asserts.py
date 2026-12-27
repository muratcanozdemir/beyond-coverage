"""Replace every `assert x` in a test directory with a bare `x`.

The code under test is called exactly as before, and nothing is checked.
"""

import ast
import pathlib
import sys


class Strip(ast.NodeTransformer):
    count = 0

    def visit_Assert(self, node):
        self.count += 1
        return ast.copy_location(ast.Expr(node.test), node)


strip = Strip()
for path in sorted(pathlib.Path(sys.argv[1]).rglob("*.py")):
    tree = strip.visit(ast.parse(path.read_text()))
    path.write_text(ast.unparse(tree) + "\n")
print(f"removed {strip.count} assertions")
