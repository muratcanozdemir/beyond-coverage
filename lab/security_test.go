package policy

// Play the attacker against gated's policy: describe a package as a scan would
// report it, and see whether it gets in. No real package is involved.

import (
	"encoding/json"
	"fmt"
	"os"
	"strings"
	"testing"

	"github.com/muratcanozdemir/gated/internal/resolver"
	"github.com/muratcanozdemir/gated/internal/scanner"
)

func TestBeyondCoverage(t *testing.T) {
	engine, err := NewEngine(os.Getenv("POLICY_DIR"))
	if err != nil {
		t.Fatal(err)
	}
	if err := engine.ValidatePolicies(); err != nil {
		t.Fatal(err)
	}
	mit := []string{"MIT"}
	vulns := func(n int, severity string) (out []scanner.Vulnerability) {
		for i := range n {
			out = append(out, scanner.Vulnerability{ID: fmt.Sprintf("CVE-0000-%d", i), Severity: severity})
		}
		return out
	}
	for _, c := range []struct {
		what, name string
		licenses   []string
		vulns      []scanner.Vulnerability
		errors     []string
	}{
		{"a clean, popular package", "requests", mit, nil, nil},
		{"a name on the blocklist", "colourama", mit, nil, nil},
		{"one edit from a popular name", "reqeusts", mit, nil, nil},
		{"two edits from a popular name", "reqeust", mit, nil, nil},
		{"a popular name with a plausible prefix", "python-requests", mit, nil, nil},
		{"no license", "leftpadder", nil, nil, nil},
		{"one critical vulnerability", "leftpadder", mit, vulns(1, "critical"), nil},
		{"15 medium vulnerabilities", "leftpadder", mit, vulns(15, "medium"), nil},
		{"the vulnerability scanner failed", "leftpadder", mit, nil, []string{"grype: exit status 1"}},
		{"new, unknown, and malicious inside", "leftpadder", mit, nil, nil},
	} {
		input, err := json.Marshal(scanner.ScanResult{
			Package:         &resolver.Package{Ecosystem: "pypi", Name: c.name, Version: "1.0.0"},
			Licenses:        c.licenses,
			Vulnerabilities: c.vulns,
			Errors:          c.errors,
		})
		if err != nil {
			t.Fatal(err)
		}
		verdict, err := engine.Evaluate(input)
		if err != nil {
			t.Fatal(err)
		}
		answer := "ALLOWED"
		if !verdict.Allowed {
			answer = "denied: " + strings.SplitN(strings.SplitN(verdict.Reasons[0], ":", 2)[0], " CVE", 2)[0]
		}
		fmt.Printf("RESULT %-40s %-16s %s\n", c.what, c.name, answer)
	}
}
