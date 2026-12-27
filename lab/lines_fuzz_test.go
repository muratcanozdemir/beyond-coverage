// The same check as nf-doctor's FuzzParseLog, seeded with single lines of its
// test logs instead of whole files.

package explain

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func FuzzParseLogLines(f *testing.F) {
	logs, _ := filepath.Glob("testdata/*.log")
	for _, p := range logs {
		b, err := os.ReadFile(p)
		if err != nil {
			f.Fatal(err)
		}
		for line := range strings.SplitSeq(string(b), "\n") {
			f.Add(line)
		}
	}
	f.Fuzz(func(_ *testing.T, text string) {
		parseLog(text) // must not panic
	})
}
