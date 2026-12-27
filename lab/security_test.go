package gate

// Play the attacker against gated: put a file where a package manager would,
// under a name of the attacker's choosing, and see whether it is ever judged.
// The naming rules are gated's own, copied unchanged.

import (
	"fmt"
	"testing"
)

// judged follows what the daemon does with a new file, up to the point where
// it would scan it.
func judged(path, ecosystem string) string {
	if ResolveInPlace(path, ecosystem) != nil {
		return "scanned"
	}
	if IsDerived(path, ecosystem) || isMetadataFile(path) || !isArtifactFile(path) {
		return "NOT SEEN"
	}
	if Resolve(path, ecosystem) == nil {
		return "ALLOWED UNSCANNED"
	}
	return "scanned"
}

func TestBeyondCoverage(t *testing.T) {
	for _, file := range []string{
		"requests-2.32.0-py3-none-any.whl",
		"requests-2.32.0.tar.gz",
		"requests-2.32.0.zip",
		"requests-2.32.0.tar.bz2",
		"requests-2.32.0.tar.xz",
		"requests.tar.gz",
		".requests-2.32.0-py3-none-any.whl",
	} {
		fmt.Printf("RESULT %-36s %s\n", file, judged("/home/u/.cache/pip/"+file, "pypi"))
	}
}
