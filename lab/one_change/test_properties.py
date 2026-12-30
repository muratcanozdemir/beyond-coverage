"""Things that must always hold, according to the docs and the specifications."""

import importlib
import pickle
from pathlib import Path

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from packaging.licenses import canonicalize_license_expression
from packaging.markers import Marker, default_environment
from packaging.metadata import Metadata, parse_email
from packaging.requirements import Requirement
from packaging.specifiers import Specifier, SpecifierSet
from packaging.tags import (
    Tag,
    android_platforms,
    compatible_tags,
    cpython_tags,
    generic_tags,
    interpreter_name,
    interpreter_version,
    ios_platforms,
    mac_platforms,
    parse_tag,
    platform_tags,
    sys_tags,
)
from packaging.utils import (
    canonicalize_name,
    canonicalize_version,
    is_normalized_name,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import Version, parse

CFG = settings(derandomize=True, max_examples=200, database=None, deadline=None)


def mod(name):
    return importlib.import_module("packaging." + name)


# ---------------------------------------------------------------- strategies
num = st.integers(0, 30)


@st.composite
def versions(draw, local=True, epoch=True):
    s = ""
    if epoch and draw(st.booleans()):
        s += f"{draw(st.integers(0, 3))}!"
    s += ".".join(map(str, draw(st.lists(num, min_size=1, max_size=4))))
    if draw(st.booleans()):
        s += draw(st.sampled_from(["a", "b", "rc"])) + str(draw(num))
    if draw(st.booleans()):
        s += f".post{draw(num)}"
    if draw(st.booleans()):
        s += f".dev{draw(num)}"
    if local and draw(st.booleans()):
        parts = st.sampled_from(["0", "1", "12", "abc", "b2", "ubuntu"])
        s += "+" + ".".join(draw(st.lists(parts, min_size=1, max_size=3)))
    return s


@st.composite
def specifiers(draw):
    op = draw(st.sampled_from(["==", "!=", "<=", ">=", "<", ">", "~=", "==*", "!=*"]))
    if op.endswith("*"):
        rel = ".".join(map(str, draw(st.lists(num, min_size=1, max_size=3))))
        return f"{op[:2]}{rel}.*"
    v = draw(versions(local=op in ("==", "!=")))
    if op == "~=":
        assume("." in v.split("!")[-1].split("a")[0].split("b")[0].split("rc")[0].split(".post")[0].split(".dev")[0])
    return op + v


spec_sets = st.lists(specifiers(), max_size=3).map(",".join)

names = st.from_regex(r"\A[A-Za-z0-9]([A-Za-z0-9._-]{0,10}[A-Za-z0-9])?\Z")

marker_atoms = st.one_of(
    st.tuples(
        st.sampled_from(["os_name", "sys_platform", "platform_machine", "platform_system"]),
        st.sampled_from(["==", "!=", "in", "not in"]),
        st.sampled_from(["posix", "linux", "win32", "x86_64", ""]),
    ).map(lambda t: f'{t[0]} {t[1]} "{t[2]}"'),
    st.tuples(
        st.sampled_from(["python_version", "python_full_version", "implementation_version"]),
        st.sampled_from(["==", "!=", "<", "<=", ">", ">="]),
        st.sampled_from(["2.7", "3.8", "3.14", "3.14.7", "4"]),
    ).map(lambda t: f'{t[0]} {t[1]} "{t[2]}"'),
)
markers = st.recursive(
    marker_atoms,
    lambda inner: st.tuples(inner, st.sampled_from(["and", "or"]), inner).map(
        lambda t: f"({t[0]} {t[1]} {t[2]})"
    ),
    max_leaves=5,
)


@st.composite
def requirement_strings(draw):
    s = draw(names)
    extras = draw(st.lists(names, max_size=3))
    if extras:
        s += "[" + ",".join(extras) + "]"
    tail = draw(st.sampled_from(["spec", "url", "none"]))
    if tail == "spec":
        s += draw(spec_sets)
    elif tail == "url":
        s += " @ https://example.invalid/" + draw(names) + " "
    if draw(st.booleans()):
        s += "; " + draw(markers)
    return s


# ---------------------------------------------------------------- versions
@CFG
@given(versions())
def test_version_str_round_trips_and_is_stable(s):
    v = Version(s)
    again = Version(str(v))
    assert again == v and str(again) == str(v)
    assert hash(again) == hash(v)
    assert parse(s) == v
    assert repr(v) == f"<Version('{v}')>"


@CFG
@given(versions(), versions())
def test_version_comparisons_are_coherent(a, b):
    x, y = Version(a), Version(b)
    assert [x < y, x == y, x > y].count(True) == 1
    assert (x <= y) == (x < y or x == y)
    assert (x >= y) == (x > y or x == y)
    assert (x != y) == (not x == y)
    assert (x < y) == (y > x)
    if x == y:
        assert hash(x) == hash(y)


@CFG
@given(st.lists(versions(), min_size=3, max_size=8))
def test_version_order_is_transitive(items):
    ordered = sorted(map(Version, items))
    for i, low in enumerate(ordered):
        for high in ordered[i:]:
            assert low <= high and not high < low


@CFG
@given(versions())
def test_version_attributes_agree_with_each_other(s):
    v = Version(s)
    assert v.is_prerelease == (v.pre is not None or v.dev is not None)
    assert v.is_postrelease == (v.post is not None)
    assert v.is_devrelease == (v.dev is not None)
    padded = v.release + (0, 0, 0)
    assert (v.major, v.minor, v.micro) == padded[:3]
    assert v.public == str(v).split("+")[0]
    assert (v.local is None) == ("+" not in str(v))
    base = (f"{v.epoch}!" if v.epoch else "") + ".".join(map(str, v.release))
    assert v.base_version == base


@CFG
@given(versions())
def test_version_pickles(s):
    v = Version(s)
    w = pickle.loads(pickle.dumps(v))
    assert w == v and str(w) == str(v) and hash(w) == hash(v)


@CFG
@given(versions())
def test_canonicalize_version(s):
    for strip in (True, False):
        c = canonicalize_version(s, strip_trailing_zero=strip)
        assert Version(c) == Version(s)
        assert canonicalize_version(c, strip_trailing_zero=strip) == c
        assert canonicalize_version(Version(s), strip_trailing_zero=strip) == c
    assert canonicalize_version(s, strip_trailing_zero=False) == str(Version(s))


# ---------------------------------------------------------------- specifiers
@CFG
@given(specifiers())
def test_specifier_round_trips(s):
    sp = Specifier(s)
    again = Specifier(str(sp))
    assert again == sp and hash(again) == hash(sp) and sp == str(sp)
    assert str(sp) == sp.operator + sp.version
    assert pickle.loads(pickle.dumps(sp)) == sp


@CFG
@given(spec_sets)
def test_specifier_set_round_trips(s):
    ss = SpecifierSet(s)
    again = SpecifierSet(str(ss))
    assert again == ss and hash(again) == hash(ss)
    assert len(list(ss)) == len(ss)
    assert SpecifierSet(list(ss)) == ss
    assert pickle.loads(pickle.dumps(ss)) == ss


@CFG
@given(spec_sets, st.lists(versions(), max_size=8), st.sampled_from([True, False]))
def test_filter_agrees_with_contains_when_prereleases_explicit(s, items, pre):
    ss = SpecifierSet(s)
    expected = [i for i in items if ss.contains(i, prereleases=pre)]
    assert list(ss.filter(items, prereleases=pre)) == expected


@CFG
@given(spec_sets, st.lists(versions(), max_size=8))
def test_default_filter_is_a_subsequence_and_accepts_both_forms(s, items):
    ss = SpecifierSet(s)
    out = list(ss.filter(items))
    it = iter(items)
    assert all(any(o == i for i in it) for o in out)
    assert list(ss.filter(map(Version, items))) == [Version(o) for o in out]
    for i in items:
        assert ss.contains(i) == ss.contains(Version(i)) == (i in ss)


@CFG
@given(spec_sets, versions())
def test_prereleases_false_rejects_every_prerelease(s, v):
    assume(Version(v).is_prerelease)
    assert not SpecifierSet(s).contains(v, prereleases=False)
    assert not SpecifierSet(s, prereleases=False).contains(v)


@CFG
@given(spec_sets, versions())
def test_installed_prerelease_judged_like_allowing_prereleases(s, v):
    ss = SpecifierSet(s, prereleases=False)
    assert ss.contains(v, installed=True) == ss.contains(v, prereleases=True)


@CFG
@given(spec_sets, st.lists(versions(), min_size=1, max_size=8))
def test_unsatisfiable_sets_contain_nothing(s, items):
    ss = SpecifierSet(s)
    if ss.is_unsatisfiable():
        assert not any(ss.contains(i, prereleases=True) for i in items)


def test_unsatisfiable_documented_examples():
    assert SpecifierSet(">=2.0,<1.0").is_unsatisfiable()
    assert not SpecifierSet(">=1.0,<2.0").is_unsatisfiable()
    assert not (SpecifierSet(">=3.9,<4.0") & SpecifierSet("==3.12.*")).is_unsatisfiable()
    assert (SpecifierSet(">=3.13,<4.0") & SpecifierSet("==3.12.*")).is_unsatisfiable()


# ---------------------------------------------------------------- markers / requirements
@CFG
@given(markers)
def test_marker_round_trips(s):
    m = Marker(s)
    again = Marker(str(m))
    assert str(again) == str(m) and again == m and hash(again) == hash(m)
    assert again.evaluate() == m.evaluate()
    assert pickle.loads(pickle.dumps(m)) == m


@CFG
@given(markers)
def test_marker_default_environment_is_the_current_one(s):
    m = Marker(s)
    assert m.evaluate() == m.evaluate(default_environment())
    assert m.evaluate({}) == m.evaluate()


def test_default_environment_keys():
    env = default_environment()
    assert set(env) == {
        "implementation_name", "implementation_version", "os_name", "platform_machine",
        "platform_release", "platform_system", "platform_version", "python_full_version",
        "platform_python_implementation", "python_version", "sys_platform",
    }
    assert all(isinstance(x, str) for x in env.values())


@CFG
@given(requirement_strings())
def test_requirement_round_trips(s):
    r = Requirement(s)
    again = Requirement(str(r))
    assert again == r and hash(again) == hash(r) and str(again) == str(r)
    assert (again.name, again.url, again.extras, again.specifier, again.marker) == (
        r.name, r.url, r.extras, r.specifier, r.marker)
    assert pickle.loads(pickle.dumps(r)) == r


# ---------------------------------------------------------------- names and filenames
@CFG
@given(names)
def test_canonical_name_is_normalized_and_idempotent(n):
    c = canonicalize_name(n, validate=True)
    assert canonicalize_name(c) == c
    assert is_normalized_name(c)
    assert is_normalized_name(n) == (n == c)


tag_part = st.from_regex(r"\A[a-z][a-z0-9_]{0,6}\Z")


@CFG
@given(names, versions(local=False), st.one_of(st.none(), st.tuples(st.integers(0, 99), st.sampled_from(["", "abc"]))),
       tag_part, tag_part, tag_part)
def test_wheel_filename_parses_into_its_parts(n, v, build, i, a, p):
    project = canonicalize_name(n).replace("-", "_")
    b = f"-{build[0]}{build[1]}" if build else ""
    name, version, got_build, tags = parse_wheel_filename(f"{project}-{v}{b}-{i}-{a}-{p}.whl")
    assert name == canonicalize_name(n) and version == Version(v)
    assert got_build == (tuple(build) if build else ())
    assert tags == frozenset({Tag(i, a, p)})


@CFG
@given(names, versions(local=False), st.sampled_from([".tar.gz", ".zip"]))
def test_sdist_filename_parses_into_its_parts(n, v, ext):
    project = canonicalize_name(n).replace("-", "_")
    assert parse_sdist_filename(f"{project}-{v}{ext}") == (canonicalize_name(n), Version(v))


# ---------------------------------------------------------------- tags
@CFG
@given(tag_part, tag_part, tag_part)
def test_tag_equality_hash_and_str(i, a, p):
    t = Tag(i, a, p)
    assert t == Tag(i.upper(), a.upper(), p.upper()) and hash(t) == hash(Tag(i, a, p))
    assert (t.interpreter, t.abi, t.platform) == (i, a, p)
    assert parse_tag(str(t)) == frozenset({t})
    assert pickle.loads(pickle.dumps(t)) == t


def test_sys_tags_of_running_interpreter():
    tags = list(sys_tags())
    assert tags and len(tags) == len(set(tags))
    mine = interpreter_name() + interpreter_version()
    assert tags[0].interpreter == mine
    assert Tag("py3", "none", "any") in tags
    plats = list(platform_tags())
    assert {t.platform for t in tags} <= set(plats) | {"any"}


@CFG
@given(st.integers(2, 20), st.lists(tag_part, min_size=1, max_size=3, unique=True))
def test_generated_tags_have_no_duplicates_and_stay_on_requested_platforms(minor, plats):
    for tags in (
        list(cpython_tags((3, minor), [f"cp3{minor}"], plats)),
        list(compatible_tags((3, minor), f"cp3{minor}", plats)),
        list(generic_tags("xx3", ["abi"], plats)),
    ):
        assert len(tags) == len(set(tags))
        assert {t.platform for t in tags} <= set(plats) | {"any"}


@CFG
@given(st.integers(10, 15), st.sampled_from(["x86_64", "arm64"]))
def test_mac_platforms_are_well_formed_and_newest_first(minor, arch):
    out = list(mac_platforms((10, minor), arch))
    assert len(out) == len(set(out))
    minors = [int(p.split("_")[2]) for p in out]
    assert all(p.startswith("macosx_10_") for p in out)
    assert minors == sorted(minors, reverse=True) and all(m <= minor for m in minors)


@CFG
@given(st.integers(16, 40), st.sampled_from(["arm64_v8a", "x86_64"]))
def test_android_platforms_count_down(level, abi):
    out = list(android_platforms(level, abi))
    assert out == [f"android_{n}_{abi}" for n in range(level, 15, -1)]


@CFG
@given(st.integers(12, 18), st.integers(0, 9))
def test_ios_platforms_count_down(major, minor):
    out = list(ios_platforms((major, minor), "arm64_iphoneos"))
    assert out[0] == f"ios_{major}_{minor}_arm64_iphoneos"
    assert out[-1] == "ios_12_0_arm64_iphoneos"
    keys = [tuple(map(int, p.split("_")[1:3])) for p in out]
    assert keys == sorted(set(keys), reverse=True)


@CFG
@given(st.lists(st.integers(0, 5), min_size=1, max_size=5, unique=True),
       st.lists(st.lists(st.integers(0, 7), min_size=1, max_size=3), max_size=6))
def test_compatible_tags_selector_filters_and_prioritises(supported, candidates):
    # Signature not in the rst docs; assumed: selector(supported)(pairs of (thing, tags)) -> things.
    make = mod("tags").create_compatible_tags_selector
    select = make([Tag(f"py{i}", "none", "any") for i in supported])
    pairs = [(n, frozenset(Tag(f"py{i}", "none", "any") for i in tags))
             for n, tags in enumerate(candidates)]
    out = list(select(pairs))
    rank = {n: min((supported.index(i) for i in tags if i in supported), default=None)
            for n, tags in enumerate(candidates)}
    assert sorted(out) == [n for n in rank if rank[n] is not None]
    assert [rank[n] for n in out] == sorted(rank[n] for n in out)


# ---------------------------------------------------------------- metadata
line = st.from_regex(r"\A[A-Za-z0-9][A-Za-z0-9 ,.]{0,20}[A-Za-z0-9]\Z")


@CFG
@given(names, versions(local=False), line, st.lists(line.map(lambda s: s.replace(",", "")), max_size=3),
       st.lists(requirement_strings(), max_size=3), st.text("abc xyz\n#*é", max_size=40))
def test_metadata_survives_as_rfc822(n, v, summary, keywords, reqs, description):
    description = "x" + description + "x"
    raw = {"metadata_version": "2.4", "name": n, "version": v, "summary": summary,
           "requires_dist": reqs, "description": description, "license_expression": "MIT"}
    if keywords:
        raw["keywords"] = keywords
    first = Metadata.from_raw(raw)
    second = Metadata.from_email(first.as_rfc822().as_bytes())
    assert second.name == n and second.version == Version(v)
    assert second.summary == summary and second.description.rstrip("\n") == description.rstrip("\n")
    assert (second.requires_dist or []) == (first.requires_dist or [])
    assert second.keywords == first.keywords
    assert second.license_expression == "MIT"


@CFG
@given(names, versions())
def test_parse_email_str_and_bytes_agree(n, v):
    text = f"Metadata-Version: 2.3\nName: {n}\nVersion: {v}\n"
    assert parse_email(text) == parse_email(text.encode())
    raw, unparsed = parse_email(text)
    assert raw == {"metadata_version": "2.3", "name": n, "version": v} and unparsed == {}


# ---------------------------------------------------------------- licenses
license_ids = st.sampled_from(["mit", "Apache-2.0", "bsd-3-clause", "GPL-3.0-only", "mpl-2.0+", "LicenseRef-My-1"])
license_exprs = st.recursive(
    license_ids,
    lambda e: st.tuples(e, st.sampled_from(["and", "OR"]), e).map(lambda t: f"({t[0]} {t[1]} {t[2]})"),
    max_leaves=5,
)


@CFG
@given(license_exprs)
def test_license_canonicalization_is_idempotent(s):
    c = canonicalize_license_expression(s)
    assert canonicalize_license_expression(c) == c
    assert canonicalize_license_expression(s.upper().replace("LICENSEREF", "LicenseRef")).lower() == c.lower()


# ---------------------------------------------------------------- pylock
hashes = st.fixed_dictionaries({"sha256": st.text("0123456789abcdef", min_size=8, max_size=8)})


@st.composite
def package_dicts(draw):
    name = canonicalize_name(draw(names))
    d = {"name": name}
    kind = draw(st.sampled_from(["wheels", "sdist", "archive", "vcs", "directory"]))
    if kind in ("wheels", "sdist"):
        v = str(Version(draw(versions(local=False, epoch=False))))
        d["version"] = v
        stem = name.replace("-", "_") + "-" + v
        if kind == "wheels":
            d["wheels"] = [{"url": f"https://e.invalid/{stem}-py3-none-any.whl", "hashes": draw(hashes)}]
        else:
            d["sdist"] = {"url": f"https://e.invalid/{stem}.tar.gz", "hashes": draw(hashes)}
    elif kind == "archive":
        d["archive"] = {"url": "https://e.invalid/a.tar.gz", "hashes": draw(hashes)}
    elif kind == "vcs":
        d["vcs"] = {"type": "git", "url": "https://e.invalid/r.git", "commit-id": "a" * 40}
    else:
        d["directory"] = {"path": "./sub"}
    return d


@CFG
@given(st.lists(package_dicts(), max_size=4))
def test_pylock_round_trips(packages):
    Pylock = mod("pylock").Pylock
    d = {"lock-version": "1.0", "created-by": "t", "packages": packages}
    lock = Pylock.from_dict(d)
    lock.validate()
    assert dict(lock.to_dict()) == d
    assert Pylock.from_dict(lock.to_dict()) == lock


@CFG
@given(st.one_of(st.just("pylock.toml"), st.from_regex(r"\Apylock\.[a-z0-9_-]{1,8}\.toml\Z")))
def test_valid_pylock_paths(name):
    assert mod("pylock").is_valid_pylock_path(Path("some/dir") / name)


def test_invalid_pylock_paths():
    check = mod("pylock").is_valid_pylock_path
    for name in ("pylock..toml", "pylock.a.b.toml", "pylock.json", "Pylock.toml.bak", "my-pylock.toml"):
        assert not check(Path(name)), name


def _lock(packages, **extra):
    return mod("pylock").Pylock.from_dict(
        {"lock-version": "1.0", "created-by": "t", "packages": packages, **extra})


def _wheel(name, version="1.0", **extra):
    return {"name": name, "version": version, **extra, "wheels": [
        {"url": f"https://e.invalid/{name}-{version}-py3-none-any.whl", "hashes": {"sha256": "ab"}}]}


def test_pylock_select_picks_applicable_packages():
    lock = _lock([_wheel("yes"), _wheel("no", marker='python_version < "1"')])
    selected = list(lock.select())
    assert [p.name for p, _ in selected] == ["yes"]
    package, artifact = selected[0]
    assert artifact == package.wheels[0]


def test_pylock_select_rejects_ambiguity_and_wrong_python():
    pylock = mod("pylock")
    for lock in (
        _lock([_wheel("a", "1.0"), _wheel("a", "2.0")]),
        _lock([_wheel("a")], **{"requires-python": "<3"}),
        _lock([_wheel("a", **{"requires-python": "<3"})]),
    ):
        try:
            list(lock.select())
        except pylock.PylockSelectError:
            continue
        raise AssertionError(f"select() accepted {lock}")


# ---------------------------------------------------------------- direct_url
@st.composite
def direct_url_dicts(draw):
    kind = draw(st.sampled_from(["vcs", "archive", "dir"]))
    if kind == "vcs":
        info = {"vcs": draw(st.sampled_from(["git", "hg", "bzr", "svn"])), "commit_id": draw(st.text("0123456789abcdef", min_size=40, max_size=40))}
        if draw(st.booleans()):
            info["requested_revision"] = draw(names)
        d = {"url": "https://e.invalid/repo.git", "vcs_info": info}
    elif kind == "archive":
        d = {"url": "https://e.invalid/a.tar.gz", "archive_info": {"hashes": draw(hashes)}}
    else:
        d = {"url": "file:///home/u/p", "dir_info": {"editable": True}}
    if draw(st.booleans()):
        d["subdirectory"] = "sub/dir"
    return d


@CFG
@given(direct_url_dicts())
def test_direct_url_round_trips(d):
    DirectUrl = mod("direct_url").DirectUrl
    obj = DirectUrl.from_dict(d)
    obj.validate()
    assert dict(obj.to_dict()) == d
    assert DirectUrl.from_dict(obj.to_dict()) == obj


# ---------------------------------------------------------------- dependency groups
group_names = ["a", "b", "c", "d", "e"]


@st.composite
def group_tables(draw):
    """Acyclic: a group may only include groups later in the list."""
    table = {}
    for i, name in enumerate(group_names):
        item = names.map(lambda n: n)
        later = group_names[i + 1:]
        if later:
            item = st.one_of(item, st.sampled_from(later).map(lambda g: {"include-group": g}))
        table[name] = draw(st.lists(item, max_size=3))
    return table


def expand(table, name):
    out = []
    for item in table[name]:
        out += expand(table, item["include-group"]) if isinstance(item, dict) else [item]
    return out


@CFG
@given(group_tables(), st.sampled_from(group_names))
def test_dependency_groups_expand_includes_in_order(table, name):
    dg = mod("dependency_groups")
    expected = tuple(str(Requirement(r)) for r in expand(table, name))
    assert dg.resolve_dependency_groups(table, name) == expected
    resolver = dg.DependencyGroupResolver(table)
    assert resolver.resolve(name) == tuple(map(Requirement, expected))
    assert resolver.resolve(name) == tuple(map(Requirement, expected))
    looked = resolver.lookup(name)
    assert len(looked) == len(table[name])
    for got, item in zip(looked, table[name]):
        if isinstance(item, dict):
            assert isinstance(got, dg.DependencyGroupInclude) and got.include_group == item["include-group"]
        else:
            assert got == Requirement(item)


def test_exception_group_holds_message_and_exceptions():
    errors = mod("errors")
    inner = [ValueError("x"), TypeError("y")]
    group = errors.ExceptionGroup("msg", inner)
    assert group.message == "msg" and list(group.exceptions) == inner
