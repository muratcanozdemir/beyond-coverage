#!/bin/sh
# What does a tiered test run choose to run for a change?
. "$(dirname "$0")/common.sh"
fetch terraform-provider-sonarqube c155d8ebff921fa58fcd17c53668264ea8225484 schedule

sed -n 's/^func \(TestAcc[A-Za-z0-9_]*\)(t \*testing\.T).*/\1/p' internal/provider/*_test.go >"$WORK/tests"
total=$(wc -l <"$WORK/tests")

# pick: the files on stdin -> "mode tests-selected"
pick() {
	out=$(bash scripts/acc-select.sh - 2>/dev/null)
	mode=$(echo "$out" | sed -n 's/^mode=//p')
	case $mode in
	all) n=$total ;;
	none) n=0 ;;
	*) n=$(grep -cE "$(echo "$out" | sed -n 's/^run=//p')" "$WORK/tests") ;;
	esac
	echo "$mode $n"
}

printf '%-48s %-9s %s\n' 'a change to' mode "of $total tests"
for file in README.md \
	internal/provider/resource_user_token.go \
	internal/provider/resource_qualitygate.go \
	internal/provider/resource_group.go \
	internal/provider/common.go \
	internal/provider/a_new_file.go \
	go.mod; do
	# shellcheck disable=SC2046,SC2183  # two words
	printf '%-48s %-9s %s\n' "$file" $(echo "$file" | pick)
done

printf '\nThe same rules applied to every commit in the history:\n'
git log --no-merges --format=%h | while read -r commit; do
	git diff-tree --root --no-commit-id --name-only -r "$commit" | pick
done >"$WORK/history"
awk -v total="$total" '
	{ n[$1]++; tests += $2 }
	END {
		printf "  %d commits: %d run every test, %d some, %d none\n", NR, n["all"], n["selected"], n["none"]
		printf "  on average %d of %d tests a commit\n", tests / NR, total
	}' "$WORK/history"
