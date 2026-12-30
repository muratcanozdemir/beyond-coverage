"""Agreement with independent implementations: reference models written from the
specifications, the standard library, and poetry-core (on the parts where the two
are expected to agree)."""

import email.parser
import email.policy
import importlib
import re

from hypothesis import assume, given, settings
from hypothesis import strategies as st
from poetry.core.constraints.version import Version as PoetryVersion
from poetry.core.constraints.version import parse_constraint
from poetry.core.version.markers import parse_marker

from packaging.licenses import canonicalize_license_expression
from packaging.markers import Marker
from packaging.metadata import parse_email
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import compatible_tags, cpython_tags, generic_tags
from packaging.utils import canonicalize_name
from packaging.version import Version

CFG = settings(derandomize=True, max_examples=400, database=None, deadline=None)


def mod(name):
    return importlib.import_module("packaging." + name)


# ---------------------------------------------------------------- reference: PEP 440
REF_RE = re.compile(
    r"""v?(?:(?P<epoch>\d+)!)?(?P<release>\d+(?:\.\d+)*)
    (?P<pre>[-_.]?(?P<pre_l>alpha|a|beta|b|preview|pre|c|rc)[-_.]?(?P<pre_n>\d+)?)?
    (?P<post>(?:-(?P<post_n1>\d+))|(?:[-_.]?(?:post|rev|r)[-_.]?(?P<post_n2>\d+)?))?
    (?P<dev>[-_.]?dev[-_.]?(?P<dev_n>\d+)?)?
    (?:\+(?P<local>[a-z0-9]+(?:[-_.][a-z0-9]+)*))?""",
    re.VERBOSE | re.IGNORECASE | re.ASCII,
)
PHASE = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "c": 2, "rc": 2, "pre": 2, "preview": 2}


class Ref:
    def __init__(self, s):
        m = REF_RE.fullmatch(s.strip(" \t\n\r\f\v"))
        if not m:
            raise ValueError(s)
        self.epoch = int(m["epoch"] or 0)
        self.release = tuple(int(x) for x in m["release"].split("."))
        self.pre = (PHASE[m["pre_l"].lower()], int(m["pre_n"] or 0)) if m["pre"] else None
        self.post = int(m["post_n1"] or m["post_n2"] or 0) if m["post"] else None
        self.dev = int(m["dev_n"] or 0) if m["dev"] else None
        self.local = None
        if m["local"]:
            self.local = tuple(int(x) if x.isdigit() else x for x in re.split("[-_.]", m["local"].lower()))

    def __str__(self):
        s = f"{self.epoch}!" if self.epoch else ""
        s += ".".join(map(str, self.release))
        if self.pre:
            s += ["a", "b", "rc"][self.pre[0]] + str(self.pre[1])
        if self.post is not None:
            s += f".post{self.post}"
        if self.dev is not None:
            s += f".dev{self.dev}"
        if self.local:
            s += "+" + ".".join(map(str, self.local))
        return s

    def trimmed(self):
        r = list(self.release)
        while r and r[-1] == 0:
            r.pop()
        return tuple(r)

    def key(self, local=True):
        if self.pre is not None:
            pre = (1, *self.pre)
        elif self.post is None and self.dev is not None:
            pre = (0,)
        else:
            pre = (2,)
        post = (0,) if self.post is None else (1, self.post)
        dev = (1,) if self.dev is None else (0, self.dev)
        loc = ()
        if local and self.local is not None:
            loc = tuple((1, x, "") if isinstance(x, int) else (0, 0, x) for x in self.local)
        return (self.epoch, self.trimmed(), pre, post, dev, loc)

    @property
    def is_pre(self):
        return self.pre is not None or self.dev is not None


def ref_match(op, spec, cand):
    """True/False by PEP 440, or None where the text is open to reading."""
    c = Ref(cand)
    if spec.endswith(".*"):
        s = Ref(spec[:-2])
        pad = c.release + (0,) * len(s.release)
        hit = c.epoch == s.epoch and pad[: len(s.release)] == s.release
        return hit if op == "==" else not hit
    s = Ref(spec)
    if op in ("==", "!="):
        hit = c.key(local=s.local is not None) == s.key()
        return hit if op == "==" else not hit
    if op == "<=":
        return c.key(False) <= s.key()
    if op == ">=":
        return c.key(False) >= s.key()
    if op == "~=":
        pad = c.release + (0,) * len(s.release)
        n = len(s.release) - 1
        return c.key(False) >= s.key() and c.epoch == s.epoch and pad[:n] == s.release[:n]
    same_base = (c.epoch, c.trimmed()) == (s.epoch, s.trimmed())
    if op == "<":
        if not c.key() < s.key():
            return False
        if c.is_pre and not s.is_pre and same_base:
            return None if s.post is not None else False
        return True
    assert op == ">"
    if not c.key(False) > s.key():
        return False  # includes local versions of V
    if c.post is not None and s.post is None and same_base and c.pre == s.pre:
        return None if s.dev is not None else False
    return True


num = st.sampled_from([0, 0, 1, 2, 3, 10])


@st.composite
def loose_versions(draw, local=True):
    """Any spelling PEP 440 allows."""
    sep = st.sampled_from(["", ".", "-", "_"])
    s = draw(st.sampled_from(["", "v"]))
    if draw(st.integers(0, 4)) == 0:
        s += f"{draw(num)}!"
    s += ".".join(map(str, draw(st.lists(num, min_size=1, max_size=3))))
    maybe_num = st.one_of(st.just(""), num.map(str))
    if draw(st.booleans()):
        s += draw(sep) + draw(st.sampled_from(["a", "alpha", "b", "BETA", "c", "rc", "pre", "preview"])) + draw(sep) + draw(maybe_num)
    if draw(st.booleans()):
        if draw(st.booleans()):
            s += f"-{draw(num)}"
        else:
            s += draw(sep) + draw(st.sampled_from(["post", "rev", "r"])) + draw(sep) + draw(maybe_num)
    if draw(st.booleans()):
        s += draw(sep) + "dev" + draw(sep) + draw(maybe_num)
    if local and draw(st.booleans()):
        seg = st.sampled_from(["0", "1", "007", "a", "Z", "abc", "1a"])
        s += "+" + draw(seg)
        for _ in range(draw(st.integers(0, 2))):
            s += draw(st.sampled_from([".", "-", "_"])) + draw(seg)
    return s


@CFG
@given(loose_versions())
def test_version_parse_matches_reference(s):
    v, r = Version(s), Ref(s)
    assert str(v) == str(r)
    assert (v.epoch, v.release, v.post, v.dev) == (r.epoch, r.release, r.post, r.dev)
    assert v.is_prerelease == r.is_pre


@CFG
@given(st.text("v0123456789.!+-_abcdeprstvo \n", max_size=14))
def test_version_acceptance_matches_reference(s):
    try:
        Ref(s)
        expected = True
    except ValueError:
        expected = False
    try:
        Version(s)
        got = True
    except ValueError:
        got = False
    assert got == expected


@CFG
@given(loose_versions(), loose_versions())
def test_version_order_matches_reference(a, b):
    assert (Version(a) < Version(b)) == (Ref(a).key() < Ref(b).key())
    assert (Version(a) == Version(b)) == (Ref(a).key() == Ref(b).key())


@CFG
@given(loose_versions(local=False), loose_versions(local=False))
def test_version_order_matches_poetry(a, b):
    pa, pb = PoetryVersion.parse(a), PoetryVersion.parse(b)
    assert (Version(a) < Version(b)) == (pa < pb)
    assert (Version(a) == Version(b)) == (pa == pb)


@st.composite
def clauses(draw):
    op = draw(st.sampled_from(["==", "!=", "<=", ">=", "<", ">", "~=", "==*", "!=*"]))
    if op.endswith("*"):
        rel = ".".join(map(str, draw(st.lists(num, min_size=1, max_size=3))))
        return op[:2], rel + ".*"
    v = draw(loose_versions(local=op in ("==", "!=")))
    if op == "~=":
        assume(len(Ref(v).release) >= 2)
    return op, v


@CFG
@given(clauses(), loose_versions())
def test_specifier_matches_reference(clause, cand):
    op, spec = clause
    expected = ref_match(op, spec, cand)
    assume(expected is not None)
    assert SpecifierSet(op + spec).contains(cand, prereleases=True) == expected


@CFG
@given(st.sampled_from(["<", ">", "<=", ">="]), loose_versions(local=False), st.sampled_from(
    ["", "a1", ".post1", ".dev1", "a1.post1", "a1.dev1", ".post1.dev1", "+x", ".post1+x", ".0", ".1"]))
def test_specifier_matches_reference_near_the_boundary(op, spec, suffix):
    try:
        cand = str(Version(Version(spec).base_version + suffix))
    except ValueError:
        assume(False)
    for c in (cand, str(Version(spec)) + suffix):
        try:
            Ref(c)
        except ValueError:
            continue
        expected = ref_match(op, spec, c)
        if expected is not None:
            assert SpecifierSet(op + spec).contains(c, prereleases=True) == expected, (op + spec, c)


@CFG
@given(st.lists(st.tuples(st.sampled_from([">=", "<=", "==", "!="]),
                          st.lists(num, min_size=1, max_size=3).map(lambda r: ".".join(map(str, r)))),
                max_size=3),
       st.lists(loose_versions(), max_size=7))
def test_default_prerelease_filtering_matches_reference(spec, cands):
    matching = [c for c in cands if all(ref_match(op, v, c) for op, v in spec)]
    finals = [c for c in matching if not Ref(c).is_pre]
    ss = SpecifierSet(",".join(op + v for op, v in spec))
    assert list(ss.filter(cands)) == (finals or matching)


final = st.lists(num, min_size=1, max_size=3).map(lambda r: ".".join(map(str, r)))


@CFG
@given(st.lists(st.tuples(st.sampled_from([">=", "<=", "<", ">", "==", "!="]), final), min_size=1, max_size=3), final)
def test_final_release_specifiers_match_poetry(spec, cand):
    text = ",".join(op + v for op, v in spec)
    expected = parse_constraint(text).allows(PoetryVersion.parse(cand))
    assert SpecifierSet(text).contains(cand) == expected


@CFG
@given(st.lists(clauses(), max_size=3), st.lists(loose_versions(), min_size=1, max_size=12))
def test_unsatisfiable_never_contradicts_the_reference(spec, cands):
    if SpecifierSet(",".join(op + v for op, v in spec)).is_unsatisfiable():
        for c in cands + [v.rstrip(".*") for _, v in spec]:
            assert not all(ref_match(op, v, c) is True for op, v in spec), c


# ---------------------------------------------------------------- reference: markers
ENV_KEYS = ["os_name", "sys_platform", "platform_machine", "platform_system", "implementation_name"]
words = st.sampled_from(["linux", "lin", "posix", "x86_64", "darwin", "nux"])
string_leaf = st.tuples(st.just("s"), st.sampled_from(ENV_KEYS), st.sampled_from(["==", "!=", "in", "not in"]), words)
version_leaf = st.tuples(st.just("v"), st.just("python_full_version"),
                         st.sampled_from(["==", "!=", "<", "<=", ">", ">="]),
                         st.sampled_from(["2.7.0", "3.8.0", "3.9.1", "3.10.0", "3.14.7"]))
trees = st.recursive(st.one_of(string_leaf, version_leaf),
                     lambda t: st.tuples(st.sampled_from(["and", "or"]), t, t), max_leaves=6)
environments = st.fixed_dictionaries({**{k: words for k in ENV_KEYS},
                                      "python_full_version": st.sampled_from(["2.7.0", "3.8.0", "3.9.1", "3.10.0", "3.14.7"])})


def render(t):
    if t[0] in ("s", "v"):
        return f'{t[1]} {t[2]} "{t[3]}"'
    return f"({render(t[1])} {t[0]} {render(t[2])})"


def evaluate(t, env):
    if t[0] == "and":
        return evaluate(t[1], env) and evaluate(t[2], env)
    if t[0] == "or":
        return evaluate(t[1], env) or evaluate(t[2], env)
    kind, key, op, value = t
    lhs = env[key]
    if kind == "v":
        lhs, value = tuple(map(int, lhs.split("."))), tuple(map(int, value.split(".")))
    return {"==": lambda: lhs == value, "!=": lambda: lhs != value,
            "<": lambda: lhs < value, "<=": lambda: lhs <= value,
            ">": lambda: lhs > value, ">=": lambda: lhs >= value,
            "in": lambda: lhs in value, "not in": lambda: lhs not in value}[op]()


@CFG
@given(trees, environments)
def test_marker_evaluation_matches_reference(tree, env):
    assert Marker(render(tree)).evaluate(env) == evaluate(tree, env)


# poetry-core reads "in" differently from PEP 508 (python's substring test), so
# only the other operators are compared with it.
poetry_trees = st.recursive(
    st.one_of(string_leaf.filter(lambda t: t[2] in ("==", "!=")), version_leaf),
    lambda t: st.tuples(st.sampled_from(["and", "or"]), t, t), max_leaves=6)


@CFG
@given(poetry_trees, environments)
def test_marker_evaluation_matches_poetry(tree, env):
    text = render(tree)
    assert Marker(text).evaluate(env) == parse_marker(text).validate(env)


@CFG
@given(st.sampled_from(["a", "b", "c-d"]), st.lists(st.sampled_from(["a", "b", "c-d", "C_D"]), max_size=3),
       st.sampled_from(["in", "not in"]), st.sampled_from(["extras", "dependency_groups"]))
def test_lock_file_set_markers_match_reference(item, members, op, var):
    norm = {re.sub(r"[-_.]+", "-", m).lower() for m in members}
    got = Marker(f'"{item}" {op} {var}').evaluate({var: set(members)}, context="lock_file")
    assert got == ((item in norm) == (op == "in"))


# ---------------------------------------------------------------- names and requirements
@CFG
@given(st.from_regex(r"\A[A-Za-z0-9]([A-Za-z0-9._-]{0,12}[A-Za-z0-9])?\Z"))
def test_canonical_name_matches_pep503(name):
    assert canonicalize_name(name) == re.sub(r"[-_.]+", "-", name).lower()


ident = st.from_regex(r"\A[a-z][a-z0-9]{0,6}\Z")


@CFG
@given(ident, st.sets(ident, max_size=3), st.lists(st.tuples(st.sampled_from([">=", "<", "!="]), final), max_size=3),
       st.one_of(st.none(), trees))
def test_requirement_parts_match_what_was_written(name, extras, spec, tree):
    text = name + (f"[{','.join(extras)}]" if extras else "")
    text += ",".join(op + v for op, v in spec)
    if tree:
        text += "; " + render(tree)
    r = Requirement(text)
    assert r.name == name and r.extras == extras and r.url is None
    assert {(s.operator, s.version) for s in r.specifier} == set(spec)
    assert (r.marker is None) == (tree is None)
    if tree:
        assert r.marker == Marker(render(tree))


# ---------------------------------------------------------------- reference: tags
plats = st.lists(st.sampled_from(["p1", "p2", "p3"]), min_size=1, max_size=3, unique=True)


def triples(tags):
    return [(t.interpreter, t.abi, t.platform) for t in tags]


def py_range(minor):
    return [f"py3{minor}", "py3"] + [f"py3{m}" for m in range(minor - 1, -1, -1)]


@CFG
@given(st.integers(2, 16), plats)
def test_cpython_tags_match_reference(minor, pl):
    interp = f"cp3{minor}"
    abi = interp
    expected = [(interp, abi, p) for p in pl]
    expected += [(interp, "abi3", p) for p in pl]
    expected += [(interp, "none", p) for p in pl]
    expected += [(f"cp3{m}", "abi3", p) for m in range(minor - 1, 1, -1) for p in pl]
    assert triples(cpython_tags((3, minor), [abi], pl)) == expected


@CFG
@given(st.integers(0, 16), plats, st.booleans())
def test_compatible_tags_match_reference(minor, pl, with_interp):
    interp = f"cp3{minor}" if with_interp else None
    expected = [(v, "none", p) for v in py_range(minor) for p in pl]
    if interp:
        expected.append((interp, "none", "any"))
    expected += [(v, "none", "any") for v in py_range(minor)]
    assert triples(compatible_tags((3, minor), interp, pl)) == expected


@CFG
@given(st.lists(st.sampled_from(["x", "y", "none"]), max_size=3, unique=True), plats)
def test_generic_tags_match_reference(abis, pl):
    full = abis if "none" in abis else abis + ["none"]
    assert triples(generic_tags("zz3", abis, pl)) == [("zz3", a, p) for a in full for p in pl]


# ---------------------------------------------------------------- stdlib email vs parse_email
value = st.from_regex(r"\A[A-Za-z0-9]([A-Za-z0-9 ;=:/.]{0,20}[A-Za-z0-9])?\Z")
SINGLE = {"Name": "name", "Version": "version", "Summary": "summary", "Author": "author", "License": "license"}
MULTI = {"Classifier": "classifiers", "Platform": "platforms", "Requires-Dist": "requires_dist"}


@CFG
@given(st.lists(st.tuples(st.sampled_from([*SINGLE, *MULTI, "X-Other"]), value), max_size=10),
       st.one_of(st.none(), st.text("abc \n:é", min_size=1, max_size=30).map(lambda s: "b" + s)))
def test_parse_email_matches_stdlib_parser(headers, body):
    text = "".join(f"{k}: {v}\n" for k, v in headers)
    if body is not None:
        text += "\n" + body
    msg = email.parser.Parser(policy=email.policy.compat32).parsestr(text)
    raw, unparsed = parse_email(text)
    for header, key in SINGLE.items():
        got = msg.get_all(header)
        if got is None:
            assert key not in raw and key not in unparsed
        elif len(got) == 1:
            assert raw[key] == got[0]
        else:
            assert key not in raw and unparsed[header.lower()] == got
    for header, key in MULTI.items():
        assert raw.get(key) == msg.get_all(header)
    assert unparsed.get("x-other") == msg.get_all("X-Other")
    assert raw.get("description") == body


# ---------------------------------------------------------------- reference: licenses
IDS = ["MIT", "Apache-2.0", "BSD-2-Clause", "GPL-2.0-or-later", "ISC", "Zlib", "Unlicense", "0BSD"]
EXC = ["LLVM-exception", "Classpath-exception-2.0"]


@st.composite
def license_trees(draw, depth=0):
    if depth > 2 or draw(st.booleans()):
        lid = draw(st.sampled_from(IDS))
        plus = draw(st.sampled_from(["", "+"]))
        exc = draw(st.sampled_from([None, *EXC]))
        canon = lid + plus + (f" WITH {exc}" if exc else "")
        return canon
    op = draw(st.sampled_from(["AND", "OR"]))
    return f"({draw(license_trees(depth + 1))} {op} {draw(license_trees(depth + 1))})"


@CFG
@given(license_trees(), st.sampled_from([str.lower, str.upper, str.swapcase]))
def test_license_canonical_case_is_restored(canon, transform):
    assert canonicalize_license_expression(transform(canon)) == canon


@CFG
@given(st.lists(st.sampled_from(["MIT", "ISC", "AND", "OR", "WITH", "LLVM-exception", "(", ")"]), min_size=1, max_size=7))
def test_license_grammar_matches_reference(tokens):
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def atom():
        t = take() if peek() else None
        if t == "(":
            return expr() and peek() == ")" and bool(take())
        if t not in ("MIT", "ISC"):
            return False
        if peek() == "WITH":
            take()
            return peek() == "LLVM-exception" and bool(take())
        return True

    def expr():
        if not atom():
            return False
        while peek() in ("AND", "OR"):
            take()
            if not atom():
                return False
        return True

    expected = expr() and pos == len(tokens)
    try:
        canonicalize_license_expression(" ".join(tokens))
        got = True
    except ValueError:
        got = False
    assert got == expected


# ---------------------------------------------------------------- reference: dependency groups
@CFG
@given(st.dictionaries(st.sampled_from("abcd"),
                       st.lists(st.one_of(st.sampled_from(["x", "y>=1", "z[e]"]),
                                          st.sampled_from("abcd").map(lambda g: {"include-group": g})), max_size=3),
                       min_size=1),
       st.sampled_from("abcd"))
def test_dependency_group_resolution_matches_reference(table, start):
    dg = mod("dependency_groups")

    def ref(name, seen):
        if name in seen or name not in table:
            raise KeyError(name)
        out = []
        for item in table[name]:
            out += ref(item["include-group"], seen | {name}) if isinstance(item, dict) else [item]
        return out

    try:
        expected = tuple(ref(start, frozenset()))
    except KeyError:
        expected = None
    try:
        got = dg.resolve_dependency_groups(table, start)
    except Exception:
        got = None
    assert got == expected
