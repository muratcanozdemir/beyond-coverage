"""How outputs for related inputs must relate."""

import importlib

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from packaging.licenses import canonicalize_license_expression
from packaging.markers import Marker
from packaging.metadata import Metadata, parse_email
from packaging.requirements import Requirement
from packaging.specifiers import Specifier, SpecifierSet
from packaging.tags import Tag, compatible_tags, cpython_tags, generic_tags, mac_platforms, parse_tag
from packaging.utils import canonicalize_name, canonicalize_version, parse_wheel_filename
from packaging.version import Version

CFG = settings(derandomize=True, max_examples=200, database=None, deadline=None)


def mod(name):
    return importlib.import_module("packaging." + name)


num = st.integers(0, 20)


@st.composite
def versions(draw, local=True):
    s = ""
    if draw(st.booleans()):
        s += f"{draw(st.integers(0, 2))}!"
    s += ".".join(map(str, draw(st.lists(num, min_size=1, max_size=4))))
    if draw(st.booleans()):
        s += draw(st.sampled_from(["a", "b", "rc"])) + str(draw(num))
    if draw(st.booleans()):
        s += f".post{draw(num)}"
    if draw(st.booleans()):
        s += f".dev{draw(num)}"
    if local and draw(st.booleans()):
        s += "+" + ".".join(draw(st.lists(st.sampled_from(["0", "3", "abc", "x1"]), min_size=1, max_size=3)))
    return s


release = st.lists(num, min_size=1, max_size=4).map(lambda r: ".".join(map(str, r)))
ops = st.sampled_from(["==", "!=", "<=", ">=", "<", ">"])
specs = st.one_of(
    st.tuples(ops, versions(local=False)).map("".join),
    st.tuples(st.sampled_from(["==", "!="]), release).map(lambda t: f"{t[0]}{t[1]}.*"),
    st.tuples(release, num).map(lambda t: f"~={t[0]}.{t[1]}"),
)
spec_sets = st.lists(specs, max_size=3).map(",".join)


def split_epoch(s):
    head, sep, tail = s.rpartition("!")
    return head + sep, tail


# ---------------------------------------------------------------- versions
@CFG
@given(versions(), st.sampled_from(["", "v", "V"]), st.sampled_from(["", " ", "\t", "\n"]), st.booleans())
def test_spelling_variants_are_the_same_version(s, prefix, space, upper):
    v = Version(s)
    variant = space + prefix + (s.upper() if upper else s) + space
    assert Version(variant) == v and str(Version(variant)) == str(v)


@CFG
@given(release, st.sampled_from([("a", "alpha"), ("b", "beta"), ("rc", "c"), ("rc", "pre"), ("rc", "preview")]),
       st.sampled_from(["", ".", "-", "_"]), st.sampled_from(["", ".", "-", "_"]), num)
def test_pre_release_alternative_spellings(rel, pair, s1, s2, n):
    canon, alt = pair
    assert str(Version(f"{rel}{s1}{alt}{s2}{n}")) == f"{Version(rel)}{canon}{n}"


@CFG
@given(release, st.sampled_from(["post", "rev", "r"]), st.sampled_from(["", ".", "-", "_"]), num)
def test_post_release_alternative_spellings(rel, word, sep, n):
    assert str(Version(f"{rel}{sep}{word}{n}")) == f"{Version(rel)}.post{n}"
    assert str(Version(f"{rel}-{n}")) == f"{Version(rel)}.post{n}"


@CFG
@given(release, st.sampled_from(["a", "b", "rc", ".post", ".dev"]))
def test_implicit_zero(rel, kind):
    assert Version(rel + kind) == Version(rel + kind + "0")


@CFG
@given(versions(), st.integers(1, 3))
def test_trailing_release_zeros_do_not_change_identity(s, n):
    v = Version(s)
    epoch = f"{v.epoch}!" if v.epoch else ""
    rest = str(v)[len(v.base_version):]
    padded = Version(epoch + ".".join(map(str, v.release + (0,) * n)) + rest)
    assert padded == v and hash(padded) == hash(v)
    assert canonicalize_version(padded) == canonicalize_version(v)


@CFG
@given(release, num, num, num)
def test_phase_ladder(rel, a, b, c):
    ladder = [f"{rel}.dev{a}", f"{rel}a{a}.dev{b}", f"{rel}a{a}", f"{rel}a{a}.post{b}.dev{c}",
              f"{rel}a{a}.post{b}", f"{rel}b{a}", f"{rel}rc{a}", rel, f"{rel}+x", f"{rel}+x.1",
              f"{rel}+{a}", f"{rel}.post{a}.dev{b}", f"{rel}.post{a}", f"{rel}.1"]
    parsed = [Version(x) for x in ladder]
    assert all(x < y for x, y in zip(parsed, parsed[1:])), ladder


@CFG
@given(versions(), versions(), st.integers(1, 3))
def test_higher_epoch_always_wins(a, b, bump):
    va, vb = Version(a), Version(b)
    _, tail = split_epoch(a)
    assert Version(f"{vb.epoch + bump}!{tail}") > vb
    assert Version(f"{va.epoch}!{tail}") == va


# ---------------------------------------------------------------- specifiers
@CFG
@given(specs, specs, versions(), st.sampled_from([True, False]))
def test_and_is_conjunction(a, b, v, pre):
    both = SpecifierSet(a) & SpecifierSet(b)
    expected = SpecifierSet(a).contains(v, prereleases=pre) and SpecifierSet(b).contains(v, prereleases=pre)
    assert both.contains(v, prereleases=pre) == expected
    assert both == SpecifierSet(f"{a},{b}") == SpecifierSet(f"{b},{a}")
    assert (SpecifierSet(a) & b) == both


@CFG
@given(spec_sets, versions())
def test_adding_itself_or_nothing_changes_nothing(s, v):
    ss = SpecifierSet(s)
    for other in (ss & ss, ss & SpecifierSet(""), ss & ""):
        assert other.contains(v, prereleases=True) == ss.contains(v, prereleases=True)


@CFG
@given(st.one_of(versions(local=False), release.map(lambda r: r + ".*")), versions())
def test_not_equal_is_the_negation_of_equal(spec_v, v):
    eq = Specifier("==" + spec_v).contains(v, prereleases=True)
    ne = Specifier("!=" + spec_v).contains(v, prereleases=True)
    assert eq != ne


@CFG
@given(release, num, versions())
def test_compatible_release_equals_its_expansion(head, last, v):
    a = SpecifierSet(f"~={head}.{last}")
    b = SpecifierSet(f">={head}.{last},=={head}.*")
    assert a.contains(v, prereleases=True) == b.contains(v, prereleases=True)


@CFG
@given(st.sampled_from(["==", "!=", "<=", ">=", "<", ">"]), release, versions(), st.integers(1, 2))
def test_zero_padding_of_spec_or_candidate_is_irrelevant(op, rel, v, n):
    base = Specifier(op + rel).contains(v, prereleases=True)
    assert Specifier(op + rel + ".0" * n).contains(v, prereleases=True) == base
    parsed = Version(v)
    epoch = f"{parsed.epoch}!" if parsed.epoch else ""
    padded = epoch + ".".join(map(str, parsed.release + (0,) * n)) + str(parsed)[len(parsed.base_version):]
    assert Specifier(op + rel).contains(padded, prereleases=True) == base


@CFG
@given(st.sampled_from(["<=", ">=", "=="]), versions(local=False), versions(local=False))
def test_candidate_local_label_is_ignored(op, spec_v, v):
    sp = Specifier(op + spec_v)
    assert sp.contains(v + "+abc", prereleases=True) == sp.contains(v, prereleases=True)


@CFG
@given(versions(local=False), versions())
def test_exclusive_operators_are_narrower_than_inclusive(spec_v, v):
    for strict, loose in (("<", "<="), (">", ">=")):
        if Specifier(strict + spec_v).contains(v, prereleases=True):
            assert Specifier(loose + spec_v).contains(v, prereleases=True)
            assert Version(v) != Version(spec_v)


@CFG
@given(spec_sets, st.lists(versions(), max_size=8), st.randoms(use_true_random=False))
def test_filter_commutes_with_reordering(s, items, rnd):
    ss = SpecifierSet(s)
    shuffled = list(items)
    rnd.shuffle(shuffled)
    assert sorted(ss.filter(items)) == sorted(ss.filter(shuffled))


@CFG
@given(spec_sets, st.lists(versions(), max_size=8))
def test_filter_is_idempotent(s, items):
    ss = SpecifierSet(s)
    once = list(ss.filter(items))
    assert list(ss.filter(once)) == once


@CFG
@given(spec_sets, spec_sets)
def test_unsatisfiability_is_preserved_by_narrowing(a, b):
    if SpecifierSet(a).is_unsatisfiable():
        assert (SpecifierSet(a) & SpecifierSet(b)).is_unsatisfiable()


@CFG
@given(versions(local=False), versions(local=False))
def test_crossed_bounds_are_unsatisfiable(a, b):
    lo, hi = sorted([Version(a), Version(b)])
    assume(lo < hi)
    assert SpecifierSet(f">={hi},<={lo}").is_unsatisfiable()
    assert not SpecifierSet(f">={lo},<={hi}").is_unsatisfiable()


# ---------------------------------------------------------------- markers
atoms = st.tuples(
    st.sampled_from(["os_name", "sys_platform"]),
    st.sampled_from(["==", "!=", "in", "not in"]),
    st.sampled_from(["a", "b", "ab"]),
).map(lambda t: f'{t[0]} {t[1]} "{t[2]}"')
envs = st.fixed_dictionaries({"os_name": st.sampled_from(["a", "b", "c"]),
                              "sys_platform": st.sampled_from(["a", "b", "c"])})


@CFG
@given(atoms, atoms, atoms, envs)
def test_boolean_precedence_and_commutation(a, b, c, env):
    def ev(s):
        return Marker(s).evaluate(env)

    x, y, z = ev(a), ev(b), ev(c)
    assert ev(f"{a} or {b} and {c}") == (x or (y and z))
    assert ev(f"({a} or {b}) and {c}") == ((x or y) and z)
    assert ev(f"{a} and {b}") == ev(f"{b} and {a}") == (x and y)
    assert ev(f"(({a}))") == x


@CFG
@given(atoms, atoms, atoms, envs)
def test_operator_combination_matches_boolean_logic(a, b, c, env):
    x, y, z = (Marker(s) for s in (a, b, c))
    ex, ey, ez = (m.evaluate(env) for m in (x, y, z))
    assert (x & y).evaluate(env) == (ex and ey)
    assert (x | y).evaluate(env) == (ex or ey)
    assert ((x | y) & z).evaluate(env) == ((ex or ey) and ez)
    assert Marker(str((x | y) & z)).evaluate(env) == ((ex or ey) and ez)
    assert str(x) == str(Marker(a))


@CFG
@given(atoms)
def test_quote_style_and_spacing_do_not_matter(a):
    variant = "  " + a.replace('"', "'").replace(" == ", "==").replace(" != ", "!=") + "  "
    assert Marker(variant) == Marker(a) and str(Marker(variant)) == str(Marker(a))


@CFG
@given(st.sampled_from([("==", "=="), ("!=", "!="), ("<", ">"), ("<=", ">="), (">", "<"), (">=", "<=")]),
       release, release)
def test_reversed_version_comparison(pair, value, env_value):
    op, mirrored = pair
    env = {"python_full_version": env_value}
    left = Marker(f'python_full_version {op} "{value}"').evaluate(env)
    right = Marker(f'"{value}" {mirrored} python_full_version').evaluate(env)
    assert left == right


@CFG
@given(st.from_regex(r"\A[a-z0-9]{1,4}([._-]{1,2}[a-z0-9]{1,4}){0,2}\Z"))
def test_extra_comparison_uses_normalized_names(extra):
    norm = canonicalize_name(extra)
    for spelled in (extra, extra.upper(), norm):
        assert Marker(f'extra == "{spelled}"').evaluate({"extra": norm})
        assert Marker(f'extra == "{norm}"').evaluate({"extra": spelled})


# ---------------------------------------------------------------- requirements
words = st.from_regex(r"\A[A-Za-z][A-Za-z0-9._-]{0,6}[A-Za-z0-9]\Z")


@CFG
@given(words, st.lists(words, min_size=1, max_size=4), spec_sets)
def test_requirement_ignores_spelling_order_and_spacing(name, extras, s):
    a = Requirement(f"{name}[{','.join(extras)}]{s}")
    reordered = ",".join(reversed(s.split(",")))
    b = Requirement(f"  {canonicalize_name(name).upper()} [ {' , '.join(reversed(extras + extras))} ] ( {reordered} ) "
                    if s else f"{canonicalize_name(name).upper()} [ {' , '.join(reversed(extras + extras))} ]")
    assert a == b and hash(a) == hash(b)


@CFG
@given(words, words)
def test_requirement_extra_spelling_does_not_matter(name, extra):
    a = Requirement(f"{name}[{extra}]")
    b = Requirement(f"{name}[{canonicalize_name(extra)}]")
    assert a == b and hash(a) == hash(b)


# ---------------------------------------------------------------- names, tags
@CFG
@given(words, st.sampled_from(["-", "_", ".", "--", "._-"]), st.booleans())
def test_name_separator_and_case_variants(name, sep, upper):
    c = canonicalize_name(name)
    variant = c.replace("-", sep)
    assert canonicalize_name(variant.upper() if upper else variant) == c


part = st.from_regex(r"\A[a-z][a-z0-9_]{0,4}\Z")
parts = st.lists(part, min_size=1, max_size=3, unique=True)


@CFG
@given(parts, parts, parts)
def test_compressed_tag_set_is_the_product(i, a, p):
    text = "-".join(".".join(x) for x in (i, a, p))
    assert parse_tag(text) == frozenset(Tag(x, y, z) for x in i for y in a for z in p)
    rev = "-".join(".".join(reversed(x)) for x in (i, a, p))
    assert parse_tag(rev.upper()) == parse_tag(text)


@CFG
@given(part, parts, parts, parts)
def test_wheel_filename_tags_match_parse_tag(name, i, a, p):
    text = "-".join(".".join(x) for x in (i, a, p))
    assert parse_wheel_filename(f"{name}-1.0-{text}.whl")[3] == parse_tag(text)


@CFG
@given(st.integers(3, 20), parts, parts)
def test_platforms_concatenate_within_each_tag_group(minor, p, q):
    plats = p + [x for x in q if x not in p]
    for gen in (lambda pl: cpython_tags((3, minor), ["abix"], pl),
                lambda pl: compatible_tags((3, minor), "cp3", pl),
                lambda pl: generic_tags("zz", ["abix"], pl)):
        whole = list(gen(plats))
        for one in plats:
            assert [t for t in whole if t.platform == one] == [t for t in gen([one]) if t.platform == one]


@CFG
@given(st.integers(3, 19))
def test_newer_cpython_supports_older_abi3_and_python_tags(minor):
    old = set(cpython_tags((3, minor), ["cpx"], ["p"]))
    new = set(cpython_tags((3, minor + 1), ["cpx"], ["p"]))
    assert {t for t in old if t.abi == "abi3"} <= new
    assert set(compatible_tags((3, minor), None, ["p"])) <= set(compatible_tags((3, minor + 1), None, ["p"]))


@CFG
@given(st.integers(11, 26), st.sampled_from(["x86_64", "arm64"]))
def test_newer_macos_accepts_older_platforms(major, arch):
    assert set(mac_platforms((major, 0), arch)) <= set(mac_platforms((major + 1, 0), arch))


# ---------------------------------------------------------------- metadata, licenses
@CFG
@given(words, st.permutations(["Metadata-Version: 2.3", "Version: 1.0", "Classifier: A :: B",
                               "Summary: s", "Platform: linux"]))
def test_header_order_and_name_case_do_not_matter(name, order):
    base = parse_email("\n".join(order + [f"Name: {name}"]) + "\n")
    swapped = parse_email("\n".join([f"NAME: {name}"] + [h.split(":")[0].lower() + ":" + h.split(":", 1)[1]
                                                        for h in reversed(order)]) + "\n")
    assert base == swapped


@CFG
@given(words, st.lists(words, max_size=3, unique_by=str.lower))
def test_from_raw_and_from_email_agree(name, deps):
    raw = {"metadata_version": "2.3", "name": name, "version": "1.0", "requires_dist": deps}
    text = f"Metadata-Version: 2.3\nName: {name}\nVersion: 1.0\n" + "".join(f"Requires-Dist: {d}\n" for d in deps)
    a, b = Metadata.from_raw(raw), Metadata.from_email(text)
    assert (a.name, a.version, a.requires_dist or []) == (b.name, b.version, b.requires_dist or [])


@CFG
@given(st.sampled_from(["MIT", "Apache-2.0", "LicenseRef-X"]), st.sampled_from(["ISC", "0BSD"]),
       st.sampled_from(["and", "or"]), st.sampled_from([" ", "  ", "\t"]))
def test_license_case_and_whitespace(a, b, op, ws):
    canon = f"{a} {op.upper()} {b}"
    assert canonicalize_license_expression(canon) == canon
    for variant in (f"{a.lower()}{ws}{op}{ws}{b.lower()}", f"{ws}({ws}{canon}{ws}){ws}"):
        got = canonicalize_license_expression(variant)
        assert got.lower().replace("(", "").replace(")", "").strip() == canon.lower()


# ---------------------------------------------------------------- documented-only modules
@CFG
@given(st.lists(words, min_size=1, max_size=3), st.lists(words, max_size=3))
def test_dependency_group_names_are_normalized_and_concatenate(a, b):
    dg = mod("dependency_groups")
    table = {"My_Group": a, "other.group": b, "all": [{"include-group": "my-group"},
                                                      {"include-group": "OTHER_GROUP"}]}
    res = dg.resolve_dependency_groups
    assert res(table, "all") == res(table, "my.group") + res(table, "other-group")
    assert res(table, "my-group", "other-group") == res(table, "all")


@CFG
@given(st.sampled_from(["http://", "https://"]), st.text("0123456789abcdef", min_size=8, max_size=8))
def test_direct_url_to_dict_reflects_field_changes(scheme, digest):
    du = mod("direct_url")
    obj = du.DirectUrl(url=scheme + "e.invalid/a.tar.gz", archive_info=du.ArchiveInfo(hashes={"sha256": digest}))
    obj.validate()
    d = obj.to_dict()
    assert d["url"] == scheme + "e.invalid/a.tar.gz" and d["archive_info"]["hashes"] == {"sha256": digest}
    assert du.DirectUrl.from_dict(d) == obj


@CFG
@given(st.lists(words.map(canonicalize_name), max_size=4, unique=True), st.randoms(use_true_random=False))
def test_pylock_selection_does_not_depend_on_package_order(pkgs, rnd):
    Pylock = mod("pylock").Pylock

    def select(order):
        d = {"lock-version": "1.0", "created-by": "t", "packages": [
            {"name": n, "directory": {"path": "./" + n}} for n in order]}
        return sorted(p.name for p, _ in Pylock.from_dict(d).select())

    shuffled = list(pkgs)
    rnd.shuffle(shuffled)
    assert select(pkgs) == select(shuffled) == sorted(pkgs)
