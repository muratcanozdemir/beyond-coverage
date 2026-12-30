"""Point mutmut at the functions that hold a line the fix changed."""

import ast
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import changed_lines  # noqa: E402

repo, fix, tree = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
patterns, files = set(), set()
for path, lines in changed_lines(repo, fix).items():
    module = path[4:-3].replace("/", ".").removesuffix(".__init__")
    for node in ast.parse((tree / path).read_text()).body:
        members = node.body if isinstance(node, ast.ClassDef) else [node]
        for member in members:
            if not isinstance(member, ast.FunctionDef):
                continue
            if lines & set(range(member.lineno, member.end_lineno + 1)):
                name = f"xǁ{node.name}ǁ{member.name}" if member is not node else f"x_{member.name}"
                patterns.add(f"{module}.{name}__mutmut_*")
                files.add(path)

with (tree / "pyproject.toml").open("a") as config:
    config.write(f"""
[tool.mutmut]
source_paths = ["src/packaging"]
only_mutate = {sorted(files)!r}
also_copy = ["tests", "docs", "tasks", "README.rst", "CHANGELOG.rst"]
pytest_add_cli_args = ["-p", "no:cacheprovider", "-W", "ignore::pytest.PytestRemovedIn10Warning"]
""")

# Older tests hand parametrize a one-shot chain(). mutmut collects them twice in
# one process and would find none the second time, so make those lists.
for test in (tree / "tests").glob("test_*.py"):
    text = test.read_text()
    if "itertools.chain.from_iterable(\n" in text:
        text = text.replace("itertools.chain.from_iterable(\n", "_listed(\n")
        text = text.replace(
            "\nimport itertools\n",
            "\nimport itertools\n\n\ndef _listed(groups):\n"
            "    return list(itertools.chain.from_iterable(groups))\n",
        )
        test.write_text(text)

for pattern in sorted(patterns):
    print(pattern)
