package resolver

import "testing"

func TestTrialWheelNameAndVersion(t *testing.T) {
	p := Resolve("/c/requests-2.31.0-py3-none-any.whl", "pypi")
	if p == nil || p.Name != "requests" || p.Version != "2.31.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialWheelNameIsLowercased(t *testing.T) {
	p := Resolve("/c/PyYAML-6.0-cp311-none-any.whl", "pypi")
	if p == nil || p.Name != "pyyaml" || p.Version != "6.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialWheelUnderscoreBecomesDash(t *testing.T) {
	p := Resolve("/c/typing_extensions-4.1.0-py3-none-any.whl", "pypi")
	if p == nil || p.Name != "typing-extensions" || p.Version != "4.1.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialSdistWithDashedName(t *testing.T) {
	p := Resolve("/c/python-dateutil-2.8.2.tar.gz", "pypi")
	if p == nil || p.Name != "python-dateutil" || p.Version != "2.8.2" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialSdistDotBecomesDash(t *testing.T) {
	p := Resolve("/c/zope.interface-5.0.0.tar.gz", "pypi")
	if p == nil || p.Name != "zope-interface" || p.Version != "5.0.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialGoZip(t *testing.T) {
	p := Resolve("/g/pkg/mod/cache/download/golang.org/x/sys/@v/v0.1.0.zip", "go")
	if p == nil || p.Name != "golang.org/x/sys" || p.Version != "v0.1.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialGoModFile(t *testing.T) {
	p := Resolve("/g/pkg/mod/cache/download/golang.org/x/net/@v/v0.2.0.mod", "go")
	if p == nil || p.Name != "golang.org/x/net" || p.Version != "v0.2.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialGoUppercaseEscape(t *testing.T) {
	p := Resolve("/g/pkg/mod/cache/download/github.com/!burnt!sushi/toml/@v/v1.0.0.zip", "go")
	if p == nil || p.Name != "github.com/BurntSushi/toml" || p.Version != "v1.0.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialMavenCoordinates(t *testing.T) {
	p := Resolve("/h/.m2/repository/com/google/guava/guava/32.0/guava-32.0.jar", "maven")
	if p == nil || p.Name != "com.google.guava:guava" || p.Version != "32.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialMavenPlainRepositoryDir(t *testing.T) {
	p := Resolve("/srv/repository/org/slf4j/slf4j-api/2.0/slf4j-api-2.0.jar", "maven")
	if p == nil || p.Name != "org.slf4j:slf4j-api" || p.Version != "2.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialCargoDashedCrate(t *testing.T) {
	p := Resolve("/h/.cargo/registry/cache/x/serde-json-1.0.1.crate", "cargo")
	if p == nil || p.Name != "serde-json" || p.Version != "1.0.1" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialNpmTarball(t *testing.T) {
	p := Resolve("/h/.npm/_cacache/tmp/a/left-pad-1.3.0.tgz", "npm")
	if p == nil || p.Name != "left-pad" || p.Version != "1.3.0" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialNpmContentAddressed(t *testing.T) {
	p := Resolve("/h/.npm/_cacache/content-v2/sha512/ab/cd", "npm")
	if p == nil || p.Name != "unknown" || p.Version != "unknown" {
		t.Errorf("got %+v", p)
	}
}

func TestTrialUnknownEcosystem(t *testing.T) {
	if p := Resolve("/c/x-1.0.tar.gz", "gem"); p != nil {
		t.Errorf("got %+v", p)
	}
}

func TestTrialGoInfoIsIgnored(t *testing.T) {
	if p := Resolve("/g/pkg/mod/cache/download/golang.org/x/sys/@v/v0.1.0.info", "go"); p != nil {
		t.Errorf("got %+v", p)
	}
}

func TestTrialGoZipOutsideVersionDir(t *testing.T) {
	if p := Resolve("/g/pkg/mod/cache/download/golang.org/x/sys/v0.1.0.zip", "go"); p != nil {
		t.Errorf("got %+v", p)
	}
}

func TestTrialMavenPomIsIgnored(t *testing.T) {
	if p := Resolve("/h/.m2/repository/a/b/1/b-1.pom", "maven"); p != nil {
		t.Errorf("got %+v", p)
	}
}

func TestTrialCargoWithoutVersion(t *testing.T) {
	if p := Resolve("/h/serde.crate", "cargo"); p != nil {
		t.Errorf("got %+v", p)
	}
}
