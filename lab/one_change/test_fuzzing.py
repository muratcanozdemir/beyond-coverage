"""Arbitrary and hostile input: only documented outcomes are acceptable."""

import importlib
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression
from packaging.markers import InvalidMarker, Marker, UndefinedComparison, UndefinedEnvironmentName
from packaging.metadata import InvalidMetadata, Metadata, RawMetadata, parse_email
from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, Specifier, SpecifierSet
from packaging.utils import (
    InvalidName,
    InvalidSdistFilename,
    InvalidWheelFilename,
    canonicalize_name,
    canonicalize_version,
    is_normalized_name,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import InvalidVersion, Version

CFG = settings(derandomize=True, max_examples=400, database=None, deadline=None)


def mod(name):
    return importlib.import_module("packaging." + name)


TOKENS = [
    "1", "0", ".", ".*", "*", "!", "+", "-", "_", "a", "rc", "post", "dev", "v", " ", "\t", "\n", "\x00",
    "==", "===", "!=", "~=", ">=", "<=", ">", "<", "=", ",", ";", "@", "[", "]", "(", ")", '"', "'",
    "and", "or", "in", "not", "os_name", "python_version", "extra", "extras", "dependency_groups",
    "platform_release", "https://", "name", "foo", ".whl", ".tar.gz", ".zip", "py3", "none", "any",
    "MIT", "WITH", "AND", "OR", "LicenseRef-", "é", "ſ", "K", "İ", "١", "２", "\u00a0", "\u2028", "\ud800",
]
soup = st.lists(st.sampled_from(TOKENS), max_size=12).map("".join)
hostile = st.one_of(st.text(max_size=40), soup)


def attempt(fn, *allowed):
    try:
        return True, fn()
    except allowed:
        return False, None


@CFG
@given(hostile)
def test_version(s):
    ok, v = attempt(lambda: Version(s), InvalidVersion)
    if ok:
        assert Version(str(v)) == v
    out = canonicalize_version(s)
    assert isinstance(out, str) and (ok or out == s)


@CFG
@given(hostile)
def test_accepted_versions_are_ascii(s):
    ok, v = attempt(lambda: Version("1.0" + s), InvalidVersion)
    if ok:
        assert ("1.0" + s).strip().isascii(), ascii(s)


@pytest.mark.parametrize("text", ["1.0.po\u017ft1", "\u0661.0", "1.\uff12", "1.0a\u0661", "1.0+\u017f", "1.0+\u212a"])
def test_non_ascii_lookalikes_are_not_versions(text):
    with pytest.raises(InvalidVersion):
        Version(text)


@CFG
@given(hostile)
def test_specifier(s):
    for cls in (Specifier, SpecifierSet):
        ok, sp = attempt(lambda: cls(s), InvalidSpecifier)
        if ok:
            assert cls(str(sp)) == sp
            sp.contains("1.0")
            list(sp.filter(["1.0", "2.0a1"]))


@CFG
@given(st.sampled_from(["==", "!=", "<=", ">=", "<", ">", "~=", "===", ""]), hostile, hostile)
def test_contains_and_filter_on_arbitrary_items(op, spec_v, item):
    ok, ss = attempt(lambda: SpecifierSet(op + spec_v), InvalidSpecifier)
    if not ok:
        ss = SpecifierSet(">=1")
    ran, result = attempt(lambda: ss.contains(item), InvalidVersion)
    assert not ran or isinstance(result, bool)
    ran, out = attempt(lambda: list(ss.filter([item, "1.0"])), InvalidVersion)
    assert not ran or all(x in (item, "1.0") for x in out)


@CFG
@given(hostile)
def test_unsatisfiable_on_any_accepted_set(s):
    ok, ss = attempt(lambda: SpecifierSet(s), InvalidSpecifier)
    if ok:
        assert isinstance(ss.is_unsatisfiable(), bool)


atom_side = st.one_of(
    st.sampled_from(["os_name", "python_version", "python_full_version", "platform_release", "extra",
                     "extras", "dependency_groups", "sys_platform", "implementation_version"]),
    st.text("abc019.*+-_ ~=<>!é", max_size=8).map(lambda s: f'"{s}"'),
)
atom_op = st.sampled_from(["==", "===", "!=", "~=", ">=", "<=", ">", "<", "in", "not in"])
structured_marker = st.lists(st.tuples(atom_side, atom_op, atom_side).map(" ".join), min_size=1, max_size=3).map(" and ".join)


@CFG
@given(st.one_of(hostile, structured_marker))
def test_marker_parsing(s):
    ok, m = attempt(lambda: Marker(s), InvalidMarker)
    if ok:
        assert Marker(str(m)) == m


@CFG
@given(structured_marker, st.sampled_from(["metadata", "lock_file", "requirement"]),
       st.dictionaries(st.sampled_from(["os_name", "python_version", "python_full_version", "platform_release", "extra"]),
                       st.text("abc019.+-_ é", max_size=8), max_size=3))
def test_marker_evaluation(s, context, env):
    ok, m = attempt(lambda: Marker(s), InvalidMarker)
    if ok:
        ran, result = attempt(lambda: m.evaluate(env, context=context), UndefinedComparison, UndefinedEnvironmentName)
        assert not ran or isinstance(result, bool)


@pytest.mark.parametrize("text", ["extra == os_name", "os_name == extra"])
def test_extra_against_a_variable_in_lock_file_context(text):
    attempt(lambda: Marker(text).evaluate(context="lock_file"), UndefinedComparison, UndefinedEnvironmentName)


@pytest.mark.parametrize("text", [
    "(" * 5000 + "os_name == 'a'",
    "(" * 5000 + "os_name == 'a'" + ")" * 5000,
], ids=["unbalanced", "balanced"])
def test_deeply_nested_marker(text):
    ok, m = attempt(lambda: Marker(text), InvalidMarker)
    if ok:
        assert m.evaluate({"os_name": "a"})


def test_long_flat_marker():
    text = " or ".join(["os_name == 'a'"] * 3000)
    assert Marker(text).evaluate({"os_name": "a"}) is True


@pytest.mark.parametrize("text", ["9" * 5000, "1!" + "9" * 5000, "1.0.post" + "9" * 5000],
                         ids=["release", "epoch-release", "post"])
def test_huge_numeric_version_is_parsed_or_refused_as_invalid(text):
    ok, v = attempt(lambda: Version(text), InvalidVersion)
    if ok:
        assert v == Version(text)


def test_huge_numbers_in_specifier_and_requirement():
    attempt(lambda: SpecifierSet(">=" + "9" * 5000).contains("1"), InvalidSpecifier)
    attempt(lambda: Requirement("a>=" + "9" * 5000).specifier.contains("1"), InvalidRequirement)


@CFG
@given(st.one_of(hostile, st.tuples(st.sampled_from(["name", "a-b", "x_y"]), hostile).map("".join)))
def test_requirement(s):
    ok, r = attempt(lambda: Requirement(s), InvalidRequirement)
    if ok:
        assert Requirement(str(r)) == r


@CFG
@given(hostile)
def test_names(s):
    ok, c = attempt(lambda: canonicalize_name(s, validate=True), InvalidName)
    if ok:
        assert s.isascii() and is_normalized_name(c)
    assert isinstance(canonicalize_name(s), str)
    assert isinstance(is_normalized_name(s), bool)


@pytest.mark.parametrize("name", ["a\n", "\na", "-a", "a-", "", "a b", "\u017f", "\u212a", "a/b"])
def test_invalid_names_are_refused(name):
    with pytest.raises(InvalidName):
        canonicalize_name(name, validate=True)
    assert not is_normalized_name(name)


filename = st.one_of(
    hostile,
    st.lists(hostile.map(lambda s: s[:8]), min_size=1, max_size=7).map(lambda p: "-".join(p) + ".whl"),
    st.tuples(st.sampled_from(["a", "a_b", ""]), st.sampled_from(["1", "x", ""]),
              st.sampled_from(["", "-1", "-a", "-1a", "-"]), hostile.map(lambda s: s[:12]))
    .map(lambda t: f"{t[0]}-{t[1]}{t[2]}-{t[3]}.whl"),
    hostile.map(lambda s: f"a-{s}.tar.gz"),
)


@CFG
@given(filename)
def test_wheel_filename(s):
    ok, out = attempt(lambda: parse_wheel_filename(s), InvalidWheelFilename)
    if ok:
        assert s.endswith(".whl") and isinstance(out[1], Version) and out[3]


@CFG
@given(filename)
def test_sdist_filename(s):
    ok, out = attempt(lambda: parse_sdist_filename(s), InvalidSdistFilename)
    if ok:
        assert s.endswith((".tar.gz", ".zip")) and isinstance(out[1], Version)


@pytest.mark.parametrize("name", [
    "a-1.0--none-any.whl", "a-1.0-py3--any.whl", "a-1.0-py3-none-.whl", "-1.0-py3-none-any.whl",
    "a-1.0-x-py3-none-any.whl", "a__b-1.0-py3-none-any.whl", "a-1.0-py3-none.whl", "a-1.0-py3-none-any.WHL.txt",
])
def test_malformed_wheel_filenames_are_refused(name):
    with pytest.raises(InvalidWheelFilename):
        parse_wheel_filename(name)


@CFG
@given(hostile)
def test_license(s):
    ok, c = attempt(lambda: canonicalize_license_expression(s), InvalidLicenseExpression)
    if ok:
        assert canonicalize_license_expression(c) == c


@CFG
@given(st.lists(st.sampled_from(["mit", "Apache-2.0", "LicenseRef-a", "LicenseRef-", "+", "and", "or", "with",
                                 "LLVM-exception", "(", ")", " "]), max_size=8).map(" ".join),
       st.sampled_from([" ", ""]))
def test_structured_license(s, joiner):
    text = s if joiner else s.replace(" +", "+").replace("- ", "-")
    ok, c = attempt(lambda: canonicalize_license_expression(text), InvalidLicenseExpression)
    if ok:
        assert canonicalize_license_expression(c) == c


@pytest.mark.parametrize("text", ["LicenseRef-a+", "mit OR LicenseRef-a+", "MIT WITH MIT", "LLVM-exception",
                                  "MIT++", "+", "()", "MIT ()", "__import__('os')", "MIT (ISC)"])
def test_bad_license_expressions_are_refused(text):
    with pytest.raises(InvalidLicenseExpression):
        canonicalize_license_expression(text)


# ---------------------------------------------------------------- metadata
RAW_KEYS = sorted(RawMetadata.__annotations__)
HEADERS = [k.replace("_", "-") for k in RAW_KEYS if k != "description"] + [
    "Keywords", "Project-URL", "Content-Type", "Content-Transfer-Encoding", "Description", "X-Y"]
headers = st.lists(st.tuples(st.sampled_from(HEADERS), hostile), max_size=8).map(
    lambda hs: "".join(f"{k}: {v}\n" for k, v in hs))
email_input = st.one_of(
    st.binary(max_size=80), st.text(max_size=60), headers, st.tuples(headers, st.binary(max_size=30)).map(
        lambda t: t[0].encode("utf-8", "surrogatepass") + t[1]))


@CFG
@given(email_input)
def test_parse_email(data):
    if isinstance(data, str):
        try:
            data.encode()
        except UnicodeEncodeError:
            return  # a str holding surrogates is not text
    raw, unparsed = parse_email(data)
    assert set(raw) <= set(RAW_KEYS)
    for key, val in raw.items():
        kind = RawMetadata.__annotations__[key]
        kind = getattr(kind, "__forward_arg__", str(kind))
        expected = list if kind.startswith("list") else dict if kind.startswith("dict") else str
        assert isinstance(val, expected), (key, val)
    assert all(isinstance(v, list) for v in unparsed.values())


def check_metadata(fn):
    try:
        md = fn()
    except mod_group() as group:
        assert all(isinstance(e, InvalidMetadata) for e in group.exceptions), group.exceptions
        return
    for field in RAW_KEYS:
        getattr(md, field)
    md.as_rfc822()


def mod_group():
    from packaging import metadata
    return metadata.ExceptionGroup


@CFG
@given(headers)
def test_metadata_from_email(data):
    try:
        data.encode()
    except UnicodeEncodeError:
        return
    check_metadata(lambda: Metadata.from_email("Metadata-Version: 2.4\nName: a\nVersion: 1\n" + data))
    check_metadata(lambda: Metadata.from_email(data))


junk_value = st.one_of(hostile, st.lists(hostile, max_size=3), st.dictionaries(hostile, hostile, max_size=2))


def raw_value(key):
    kind = RawMetadata.__annotations__[key]
    kind = getattr(kind, "__forward_arg__", str(kind))
    if kind.startswith("list"):
        return st.lists(hostile, max_size=3)
    if kind.startswith("dict"):
        return st.dictionaries(hostile, hostile, max_size=2)
    return hostile


@CFG
@given(st.lists(st.sampled_from(RAW_KEYS), max_size=5, unique=True).flatmap(
    lambda ks: st.fixed_dictionaries({k: raw_value(k) for k in ks})))
def test_metadata_from_raw(extra):
    base = {"metadata_version": "2.5", "name": "a", "version": "1"}
    check_metadata(lambda: Metadata.from_raw({**base, **extra}))


@pytest.mark.parametrize("field,value", [
    ("name", "-bad-"), ("version", "not a version"), ("metadata_version", "9.9"),
    ("summary", "two\nlines"), ("requires_dist", ["!!"]), ("requires_python", "wat"),
    ("dynamic", ["name"]), ("dynamic", ["version"]), ("provides_extra", ["-x"]),
    ("description_content_type", "application/x-thing"), ("license_expression", "nope"),
    ("license_expression", "LicenseRef-a+"), ("license_files", ["../x"]), ("license_files", ["/x"]),
])
def test_invalid_metadata_fields_are_reported(field, value):
    raw = {"metadata_version": "2.5", "name": "a", "version": "1", field: value}
    with pytest.raises(mod_group()) as info:
        Metadata.from_raw(raw)
    # The field may be named as the raw key or as the header (License-File).
    names = {field, field.replace("_", "-"), field.replace("_", "-").removesuffix("s")}
    assert any(isinstance(e, InvalidMetadata) and e.field in names
               for e in info.value.exceptions), info.value.exceptions


@pytest.mark.parametrize("field,value", [
    ("provides_extra", ["{"]), ("license_expression", "{"), ("description_content_type", "{"),
    ("description_content_type", "text/plain\nx"),
], ids=["extra-brace", "license-brace", "content-type-brace", "content-type-newline"])
def test_awkward_characters_are_reported_as_invalid_metadata(field, value):
    raw = {"metadata_version": "2.5", "name": "a", "version": "1", field: value}
    with pytest.raises(mod_group()) as info:
        Metadata.from_raw(raw)
    assert all(isinstance(e, InvalidMetadata) for e in info.value.exceptions)


# ---------------------------------------------------------------- pylock, direct_url, dependency groups
scalar = st.one_of(st.none(), st.booleans(), st.integers(-3, 3), st.floats(allow_nan=False), soup,
                   st.sampled_from(["1.0", "a", "https://e.invalid/a-1-py3-none-any.whl", ">=3", "os_name=='a'"]))
junk = st.recursive(scalar, lambda c: st.one_of(st.lists(c, max_size=3), st.dictionaries(soup, c, max_size=3)),
                    max_leaves=6)


def keyed(keys):
    return st.dictionaries(st.sampled_from(keys), junk, max_size=5)


HASHED = ["name", "url", "path", "size", "upload-time", "hashes", "subdirectory"]
source = keyed(HASHED + ["type", "commit-id", "requested-revision", "editable"])
package = st.fixed_dictionaries({}, optional={
    "name": st.one_of(st.just("a"), junk), "version": st.one_of(st.just("1"), junk), "marker": junk,
    "requires-python": junk, "dependencies": junk, "vcs": st.one_of(source, junk),
    "directory": st.one_of(source, junk), "archive": st.one_of(source, junk), "sdist": st.one_of(source, junk),
    "wheels": st.one_of(st.lists(source, max_size=2), junk), "index": junk, "tool": junk,
    "attestation-identities": junk})
lock = st.fixed_dictionaries({}, optional={
    "lock-version": st.one_of(st.just("1.0"), junk), "created-by": st.one_of(st.just("t"), junk),
    "packages": st.one_of(st.lists(st.one_of(package, junk), max_size=3), junk), "environments": junk,
    "requires-python": junk, "extras": junk, "dependency-groups": junk, "default-groups": junk, "tool": junk})


@CFG
@given(st.one_of(lock, st.dictionaries(soup, junk, max_size=4)))
def test_pylock_from_dict(data):
    pylock = mod("pylock")
    allowed = (pylock.PylockValidationError, pylock.PylockUnsupportedVersionError)
    ok, obj = attempt(lambda: pylock.Pylock.from_dict(data), *allowed)
    if ok:
        obj.validate()
        assert pylock.Pylock.from_dict(obj.to_dict()) == obj


@pytest.mark.parametrize("package", [
    {"name": "a"},
    {"name": "a", "directory": {"path": "."}, "vcs": {"type": "git", "url": "u", "commit-id": "c"}},
    {"name": "a", "archive": {"url": "u", "hashes": {}}},
    {"name": "a", "archive": {"hashes": {"sha256": "a"}}},
    {"name": "A_B", "directory": {"path": "."}},
    {"name": "a", "version": "x", "directory": {"path": "."}},
    {"name": "a", "wheels": [{"url": "https://e.invalid/nonsense", "hashes": {"sha256": "a"}}]},
], ids=["no-source", "two-sources", "empty-hashes", "no-location", "name-not-normalized", "bad-version", "bad-wheel"])
def test_pylock_refuses_non_compliant_packages(package):
    pylock = mod("pylock")
    with pytest.raises(pylock.PylockValidationError):
        pylock.Pylock.from_dict({"lock-version": "1.0", "created-by": "t", "packages": [package]})


info = keyed(["vcs", "commit_id", "requested_revision", "hash", "hashes", "editable"])
direct = st.fixed_dictionaries({}, optional={
    "url": st.one_of(st.sampled_from(["file:///a", "https://e.invalid/a"]), junk),
    "vcs_info": st.one_of(info, junk), "archive_info": st.one_of(info, junk),
    "dir_info": st.one_of(info, junk), "subdirectory": junk})


@CFG
@given(st.one_of(direct, st.dictionaries(soup, junk, max_size=4)))
def test_direct_url_from_dict(data):
    du = mod("direct_url")
    ok, obj = attempt(lambda: du.DirectUrl.from_dict(data), du.DirectUrlValidationError)
    if ok:
        obj.validate()
        assert du.DirectUrl.from_dict(obj.to_dict()) == obj


@pytest.mark.parametrize("data", [
    {}, {"url": "https://e.invalid/a"},
    {"dir_info": {}},
    {"url": "file:///a", "dir_info": {}, "archive_info": {}},
    {"url": "https://e.invalid/a", "dir_info": {}},
    {"url": "https://e.invalid/a", "vcs_info": {"vcs": "git"}},
    {"url": "https://e.invalid/a", "vcs_info": {"commit_id": "a"}},
    {"url": 1, "archive_info": {}},
    {"url": "file:///a", "dir_info": {"editable": "yes"}},
    {"url": "https://e.invalid/a", "archive_info": {"hashes": {"sha256": 1}}},
    {"url": "https://e.invalid/a", "archive_info": {"hash": "sha256"}},
])
def test_direct_url_refuses_non_compliant_data(data):
    du = mod("direct_url")
    with pytest.raises(du.DirectUrlValidationError):
        du.DirectUrl.from_dict(data)


def leaves(exc):
    inner = getattr(exc, "exceptions", None)
    return [x for e in inner for x in leaves(e)] if inner else [exc]


group_item = st.one_of(soup, st.sampled_from(["x", {"include-group": "a"}, {"include-group": "b"}]), junk)
tables = st.dictionaries(st.one_of(st.sampled_from(["a", "b", "A"]), soup),
                         st.one_of(st.lists(group_item, max_size=3), junk), max_size=3)


@CFG
@given(tables, st.one_of(st.sampled_from(["a", "b"]), soup))
def test_dependency_groups(table, name):
    dg = mod("dependency_groups")
    allowed = (dg.DuplicateGroupNames, dg.CyclicDependencyGroup, dg.InvalidDependencyGroupObject,
               InvalidRequirement, LookupError, TypeError, ValueError)
    try:
        out = dg.resolve_dependency_groups(table, name)
    except Exception as exc:
        assert all(isinstance(e, allowed) for e in leaves(exc)), leaves(exc)
    else:
        assert all(isinstance(r, str) for r in out)


@pytest.mark.parametrize("table,error", [
    ({"a": [{"include-group": "a"}]}, "CyclicDependencyGroup"),
    ({"a": [{"include-group": "b"}], "b": [{"include-group": "A"}]}, "CyclicDependencyGroup"),
    ({"a": [], "A": []}, "DuplicateGroupNames"),
    ({"a_b": [], "a-b": [], "a": []}, "DuplicateGroupNames"),
    ({"a": [{"include-group": "a", "x": 1}]}, "InvalidDependencyGroupObject"),
    ({"a": [{}]}, "InvalidDependencyGroupObject"),
])
def test_dependency_group_documented_errors(table, error):
    dg = mod("dependency_groups")
    with pytest.raises(Exception) as caught:
        dg.resolve_dependency_groups(table, "a")
    assert any(isinstance(e, getattr(dg, error)) for e in leaves(caught.value)), leaves(caught.value)


@CFG
@given(hostile)
def test_pylock_path(s):
    check = mod("pylock").is_valid_pylock_path
    assert isinstance(check(Path(s)), bool)
