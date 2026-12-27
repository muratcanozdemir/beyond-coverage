# Shared by the experiments: each one works on a fresh clone at a fixed commit.
set -eu
export LC_ALL=C
LAB=$(cd "$(dirname "$0")" && pwd)
export LAB
WORK=${WORK:-${TMPDIR:-/tmp}/beyond-coverage}

# fetch REPO COMMIT NAME: clone into $WORK/NAME and change to it.
fetch() {
	rm -rf "${WORK:?}/$3"
	git clone -q "https://github.com/muratcanozdemir/$1" "$WORK/$3"
	cd "$WORK/$3"
	git checkout -q "$2"
}

# Hypothesis changes its settings when it sees CI; print the same everywhere.
unset CI GITHUB_ACTIONS
