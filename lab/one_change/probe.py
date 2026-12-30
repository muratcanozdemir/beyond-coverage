import sys
sys.path.insert(0, sys.argv[1]); case = sys.argv[2]
import packaging; assert packaging.__file__.startswith(sys.argv[1]), packaging.__file__
def bug():
    if case in ("16f5587","9b97201","e7f0351"):
        from packaging.specifiers import SpecifierSet as S
        if case == "16f5587": return not S(">4.1.0a2.dev1234").contains("4.1.0a2.dev1235+local", prereleases=True)
        if case == "9b97201": return str(S(">1.0.0,>1.0")) != str(S(">1.0"))
        return S(">1.0,!=1.0.post1").contains("1.0.post2", prereleases=True)
    if case in ("0a85b41","4d7875f"):
        from packaging.markers import Marker, InvalidMarker
        if case == "0a85b41":
            m = Marker('python_version < "3.10" and ((sys_platform == "linux" or sys_platform == "darwin"))')
            e = {"python_version": "3.12", "sys_platform": "darwin"}
            return Marker(str(m)).evaluate(e) != m.evaluate(e)
        try: Marker("("*5000 + 'python_version >= "3"' + ")"*5000)
        except RecursionError: return True
        except InvalidMarker: return False
    if case in ("d8e08df","189a76d"):
        from packaging.requirements import Requirement as R, InvalidRequirement
        if case == "d8e08df":
            a, b = R("foo==1.0.0"), R("foo==1.0.0.0"); return a == b and hash(a) != hash(b)
        try: R("name>=1\n"); return True
        except InvalidRequirement: return False
    if case == "cf2cdf0":
        from packaging import tags
        return any(t.abi == "abi3" for t in tags.cpython_tags((3,16), ["none","cp316t"], ["p"]))
    if case == "08bb047":
        from packaging.direct_url import DirectUrl, VcsInfo
        u = DirectUrl(url="https://user:pa@ss@g.c/r.git", vcs_info=VcsInfo(vcs="git", commit_id="a"*40))
        return "ss@" in u.to_dict()["url"]
    if case == "2d873eb":
        from packaging import metadata
        m = metadata.RFC822Message()
        try: m["ItemA"] = "a\u2028Requires-Dist: injected"; out = m.as_string()
        except Exception as e: return f"raised {type(e).__name__}"
        return any(l.startswith("Requires-Dist") for l in out.splitlines())
print(bug())
