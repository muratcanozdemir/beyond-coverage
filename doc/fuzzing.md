# Fuzzing: which inputs break it?

Slurm's accounting output has thirteen fields. Feed
[nf-doctor](https://github.com/muratcanozdemir/nf-doctor) a line with ten, with
its length check loosened, and it crashes. Every test passes and the check is
[covered](introduction.md): all the test data is well formed.

**Question:** what input would nobody think to write down, or dare to?

## The test

A fuzzer starts from seed inputs, changes them at random, and keeps the ones
that reach new code. You write what must hold for *any* input:

```go
f.Fuzz(func(t *testing.T, out string) {
	seen := map[string]bool{}
	rows := siteRows(out, seen)          // must not panic
	ids := map[string]bool{}
	for _, r := range rows {
		if ids[r.j.id] || !seen[r.j.id] {
			t.Fatalf("job %q twice, or not marked seen", r.j.id)
		}
		ids[r.j.id] = true
	}
})
```

Run it with `go test -fuzz FuzzSiteRows`. It needs no dependency beyond Go.

## The experiment

[nf-doctor](https://github.com/muratcanozdemir/nf-doctor) reads Nextflow logs and
Slurm accounting output, and has Go's built-in
[fuzz targets](https://go.dev/doc/security/fuzz/) for both. The script plants
bugs in the two parsers and runs the ordinary tests, then the fuzz target for a
minute. `line seeds` is the same log check, seeded with the single lines of the
test logs instead of whole files.

```go
{{#include ../lab/lines_fuzz_test.go}}
```

```text
{{#include ../lab/out/fuzzing.txt}}
```

```sh
{{#include ../lab/fuzzing.sh}}
```

## The oracle decides what a failure is

The log target only requires that the parser does not panic, so a wrong count
goes through it: "cached tasks are not counted" is caught by the tests and not
by any amount of this fuzzing. The accounting target also requires that no job
is counted twice, so it can catch a wrong answer, and does.

## The seeds decide where it can go

"A short accounting line" passes every ordinary test and is found by fuzzing:
this is what it is for.

Two planted crashes survived a minute of it, whole files or single lines. None
of the test logs has a `Re-submitted process` line, or an error from Nextflow's
launcher. A fuzzer can flip and splice the bytes it has, but it is unlikely to
assemble `[c1/40fd24] Re-submitted process > ` by chance, and without that no
input reaches the broken line.

The last line of the output adds that one line as a seed, and the fuzzer fails.
The seed was written knowing the bug. The lesson is in advance of any bug: seed
with every shape of input the parser looks for.

## What it still misses

A fuzz run that finds nothing has found nothing in the time it had. The rows that
read `passes` are not proofs, and one of them is a crash that no test here finds:
an error from the launcher on the very last line of a log.

All six techniques so far ran one program in one process. None has met the thing
the program talks to.

nf-doctor has since gained seeds for those lines and a test for the last-line
error. The table shows the commit before them.

## Change one thing

Add a seed of one launcher error line to `lab/lines_fuzz_test.go`, plant "an error
on the last line of the log" by hand, and run the target.

For fuzz targets over data structures, where the check is agreement with a simple
model, see [data_structures](https://github.com/muratcanozdemir/data_structures).
