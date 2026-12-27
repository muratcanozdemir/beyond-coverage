#!/bin/sh
# Try to get a file past a package gate without it being judged.
. "$(dirname "$0")/common.sh"
fetch gated aa48575fd0f322155d0e997deddd8f628bb51138 security

# An empty module: the files copied here import only Go's standard library.
rm -rf "$WORK/gate" && mkdir -p "$WORK/gate"
for file in internal/resolver/*.go; do
	case $file in
	*_test.go) ;;
	*) sed 's/^package resolver$/package gate/' "$file" >"$WORK/gate/$(basename "$file")" ;;
	esac
done
{
	printf 'package gate\n\nimport (\n\t"path/filepath"\n\t"strings"\n)\n\n'
	for name in isMetadataFile isArtifactFile; do
		sed -n "/^func $name(/,/^}/p" internal/watcher/watcher_common.go
	done
} >"$WORK/gate/filter.go"
cp "$LAB/security_test.go" "$WORK/gate/"
cd "$WORK/gate" || exit 1
go mod init gate >/dev/null 2>&1

echo 'A file appears in the pip cache:'
GOPROXY=off go test -count=1 -v ./... >"$WORK/security.log" 2>&1 || { cat "$WORK/security.log" >&2; exit 1; }
sed -n 's/^RESULT /  /p' "$WORK/security.log"

printf '\nWhere the daemon allows a package without asking its policy:\n'
grep -o 'slog\.[A-Za-z]*("[^"]*\(allowing\|failing open\)[^"]*"' "$OLDPWD/cmd/gated/main.go" | sed 's/^[^"]*/  /'
