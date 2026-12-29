#!/bin/sh
# Which of 18 new tests add anything? newevidence says, and a fault written by
# hand for each test checks it. Needs Docker.
. "$(dirname "$0")/common.sh"
fetch newevidence 532ea3a8af5119a46c27b5ac28bf4ba3efbe1768 evidence/tool
tool=$PWD
fetch gated a8b8faeeccbfcaef26e4540ee91aaf5fb108db84 evidence/old
old=$PWD
fetch gated a8b8faeeccbfcaef26e4540ee91aaf5fb108db84 evidence/new
new=$PWD
cp "$LAB/evidence/trial_test.go" internal/resolver/
git add internal/resolver/trial_test.go
git -c user.name=lab -c user.email=lab@example.invalid -c commit.gpgsign=false commit -qm 'add 18 tests'
go mod download

out="$WORK/evidence"
"$tool/replay.sh" "$new" "$(git rev-parse HEAD)" >"$out/verdicts" 2>"$out/replay.log" ||
	{ cat "$out/replay.log" >&2 && exit 1; }
(cd "$old" && go test -count=1 ./... >"$out/old.log" 2>&1) || { cat "$out/old.log" >&2 && exit 1; }

# caught DIR TEST-ARGS...: do the tests in DIR fail on the fault planted there?
caught() {
	cd "$1" || exit
	shift
	if go test -count=1 -vet=off "$@" >"$out/fault.log" 2>&1; then
		echo no
	elif grep -q 'build failed' "$out/fault.log"; then
		cat "$out/fault.log" >&2
		exit 1
	else
		echo yes
	fi
}

printf '%-28s %-18s %s\n' 'new test' 'the tool says' 'old tests see the fault'

# fault TEST OLD NEW: a fault that TEST is named for, put to the old tests.
fault() {
	file=internal/resolver/resolver.go
	python3 "$LAB/plant.py" "$new/$file" "$2" "$3"
	python3 "$LAB/plant.py" "$old/$file" "$2" "$3"
	seen=$(caught "$new" -run "^TestTrial$1\$" ./internal/resolver)
	[ "$seen" = yes ] || { echo "$1 does not see its own fault" >&2 && exit 1; }
	said=$(sed -n "s/^\(.*[^ ]\)  *internal\/resolver TestTrial$1 .*/\1/p" "$out/verdicts")
	[ -n "$said" ] || { echo "no verdict for $1" >&2 && exit 1; }
	seen=$(caught "$old" ./...)
	printf '%-28s %-18s %s\n' "$1" "$said" "$seen"
	printf '%s:%s\n' "$said" "$seen" >>"$out/tally"
	git -C "$new" checkout -q "$file"
	git -C "$old" checkout -q "$file"
}
: >"$out/tally"

fault WheelNameAndVersion 'Version:   parts[1],' 'Version:   parts[1] + "x",'
fault WheelNameIsLowercased 'return strings.ToLower(strings.ReplaceAll(strings.ReplaceAll(name, "_", "-"), ".", "-"))' 'return strings.ReplaceAll(strings.ReplaceAll(name, "_", "-"), ".", "-")'
fault WheelUnderscoreBecomesDash 'strings.ReplaceAll(name, "_", "-")' 'name'
fault SdistWithDashedName 'if idx := strings.LastIndex(trimmed, "-"); idx > 0 {
			return &Package{
				Ecosystem: "pypi"' 'if idx := strings.Index(trimmed, "-"); idx > 0 {
			return &Package{
				Ecosystem: "pypi"'
fault SdistDotBecomesDash '"_", "-"), ".", "-"))' '"_", "-"), "..", "-"))'
fault GoZip 'version := strings.TrimSuffix(base, ext)' 'version := strings.TrimPrefix(strings.TrimSuffix(base, ext), "v")'
fault GoModFile ' && !strings.HasSuffix(base, ".mod")' ''
fault GoUppercaseEscape 'Name:      unescapeGoPath(modulePath),' 'Name:      modulePath,'
fault MavenCoordinates 'groupID + ":" + artifactID,' 'groupID + "/" + artifactID,'
fault MavenPlainRepositoryDir 'repoIdx = strings.Index(groupDir, "repository/")
		if repoIdx < 0 {' 'repoIdx = strings.Index(groupDir, "repository/")
		if repoIdx <= 1000 {'
fault CargoDashedCrate 'if idx := strings.LastIndex(trimmed, "-"); idx > 0 {
			return &Package{
				Ecosystem: "cargo"' 'if idx := strings.Index(trimmed, "-"); idx > 0 {
			return &Package{
				Ecosystem: "cargo"'
fault NpmTarball 'if idx := strings.LastIndex(trimmed, "-"); idx > 0 {
			return &Package{
				Ecosystem: "npm"' 'if idx := strings.Index(trimmed, "-"); idx > 0 {
			return &Package{
				Ecosystem: "npm"'
fault NpmContentAddressed '"_cacache/content"' '"_cacache/content-v1"'
fault UnknownEcosystem 'default:
		return nil' 'default:
		return resolvePyPI(path)'
fault GoInfoIsIgnored '!strings.HasSuffix(base, ".mod")' '!strings.HasSuffix(base, ".mod") && !strings.HasSuffix(base, ".info")'
fault GoZipOutsideVersionDir 'if filepath.Base(dir) != "@v" {' 'if filepath.Base(dir) == "" {'
fault MavenPomIsIgnored 'if !strings.HasSuffix(base, ".jar") {' 'if !strings.HasSuffix(base, ".jar") && !strings.HasSuffix(base, ".pom") {'
fault CargoWithoutVersion 'Version:   trimmed[idx+1:],
				Path:      path,
			}
		}
	}

	return nil
}

// resolveNPM' 'Version:   trimmed[idx+1:],
				Path:      path,
			}
		}
		return &Package{Ecosystem: "cargo", Name: trimmed, Path: path}
	}

	return nil
}

// resolveNPM'

# count VERDICT SEEN
count() {
	grep -c "^$1:$2\$" "$out/tally" || true
}
echo
echo "flagged 'no evidence found', and the old tests see the fault too: $(count 'no evidence found' yes)"
echo "flagged, but only the new test sees the fault: $(count 'no evidence found' no)"
echo "'adds evidence', and only the new test sees the fault: $(count 'adds evidence' no)"
echo "'adds evidence', but the old tests see the fault: $(count 'adds evidence' yes)"
echo "not judged: $(grep -c '^not judged:' "$out/tally" || true)"
