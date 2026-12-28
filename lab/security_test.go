package watcher

import (
	"testing"

	"github.com/muratcanozdemir/gated/internal/resolver"
)

// What pip will install: ARCHIVE_EXTENSIONS in pip 26.2.1,
// pip/_internal/utils/filetypes.py. An attacker picks from this list.
var pipInstalls = []string{
	".whl", ".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz",
	".tar.xz", ".txz", ".tlz", ".tar.lz", ".tar.lzma",
}

func TestEveryFormatPipInstallsIsJudged(t *testing.T) {
	for _, ext := range pipInstalls {
		path := "/cache/requests-2.32.0" + ext
		if ext == ".whl" {
			path = "/cache/requests-2.32.0-py3-none-any.whl"
		}
		switch {
		case isMetadataFile(path) || !isArtifactFile(path):
			t.Errorf("%-10s never looked at", ext)
		case resolver.Resolve(path, "pypi") == nil:
			t.Errorf("%-10s allowed without a scan: no package name", ext)
		}
	}
}
