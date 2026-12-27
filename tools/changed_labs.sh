#!/bin/sh
# Which experiments does the change since commit $1 affect?
set -eu
changed=$(git diff --name-only "$1"...HEAD -- lab)
labs=$(sed -n 's/^LABS = //p' Makefile)
if echo "$changed" | grep -qE '^lab/(common|check)\.sh$'; then
	echo "$labs"
	exit
fi
for name in $labs; do
	# The script, its output, or a file or directory that the script names.
	for file in $changed; do
		base=${file##*/}
		if [ "$base" = "$name.sh" ] || [ "$base" = "$name.txt" ] || grep -qF "$base" "lab/$name.sh" ||
			{ [ "${file%/*}" != lab ] && [ "${file%/*}" != lab/out ] && grep -qF "\$LAB/$(basename "${file%/*}")" "lab/$name.sh"; }; then
			printf '%s ' "$name"
			break
		fi
	done
done
