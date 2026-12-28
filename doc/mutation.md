# Mutation: would we notice a defect?

A caller asks [lattice](coverage.md) to embed a column with a particular model.
Change one token and the library drops that choice, sending no model of the
caller's choosing to the server. Every test passes. The line is
[covered](introduction.md).

**Question:** if the program were wrong, would a test fail?

## The test

A mutation tool makes one small change to the program, a *mutant*, and runs the
tests that reach it. A test failing *kills* the mutant. One that *survives* is a
change that nothing objected to, and it tells you which assertion to write. For
the dropped model, it is this one, now in lattice's
`tests/test_mutation_gaps.py`:

```python
    semantic_embed(frame, model="embedder", dimensions=1, ...)
    payloads = _sent(route)   # what actually went to the server
    assert {(p["model"], p["dimensions"]) for p in payloads} == {("embedder", 1)}
```

It does not ask whether the call succeeded. It asks what arrived at the other
end.

## The experiment

The subject is [lattice](coverage.md) again, at the same commit, with 99% branch
coverage. The tool is [mutmut](https://mutmut.readthedocs.io/).

```text
{{#include ../lab/out/mutation.txt}}
```

```sh
{{#include ../lab/mutation.sh}}
```

1764 mutants, and 154 of them survived, in a library whose tests leave two
branches unrun. The `other` column is mutmut's "suspicious": the run ended
neither passing nor failing.

The default way mutmut starts its workers did not work here. It forks, lattice
uses Polars, Polars has threads, and hundreds of forked workers hung until they
were counted as timed out. A timeout looks like a detection in the totals.

## Reading the survivors

A survivor is a question, not a verdict. Three of them:

```diff
-    result = await client.aembed(batches[index], model=model, dimensions=dimensions)
+    result = await client.aembed(batches[index], model=None, dimensions=dimensions)
```

The caller asks for a model, lattice drops it, and every test passes. The same
was true of the options of the synchronous DataFrame functions: `system_prompt`
and `failure_mode` could be lost on the way.

```diff
-    actual = float(usage.total_tokens) if usage.total_tokens else reserved
+    actual = float(usage.total_tokens) if (usage.total_tokens) and False else reserved
```

The rate limiter is meant to charge what the server reports. Nothing checked.

```diff
-    headers["Authorization"] = f"Bearer {self.config.api_key}"
+    headers["authorization"] = f"Bearer {self.config.api_key}"
```

This one is nothing. HTTP header names ignore case, so no correct test can fail.
Such *equivalent mutants* are why a score of 100% is not the aim.

Tests for the real gaps went into lattice
([what they cover](https://github.com/muratcanozdemir/lattice/blob/main/docs/mutation-testing.md)).
They found no bug: the code did the right thing, unchecked. A run with them:

```text
{{#include ../lab/out/mutation_after.txt}}
```

## The score moves by itself

The survivors fell by only 9, though the new tests catch far more than that.
Comparing the two runs name by name, 51 survivors were newly caught, and 42
mutants recorded as caught the first time survived the second, against a test
suite with every test of the first and more. One of the 42 writes
`"Content-Type"` as `"content-type"`, which cannot be caught.

Rerunning those 42 twice in a row, 8 workers at a time, gave 8 killed both
times, then 12 and 7 timed out, and the rest survived. lattice's own suite passed
72 times in a row run 12 at a time, so this is not known to be a flaky test. The
cause is not established.

So in these runs a survivor could be trusted to be worth reading, and a kill
could not be trusted alone. Do not compare two scores that differ by a few
percent.

## What it still misses

Mutation testing asks whether the tests notice changes to the code that exists.
It says nothing about code that should exist: a check never written has no line
to mutate. And each test still tries only the inputs somebody thought of.

## Change one thing

Run `lab/mutation.sh` twice with `JOBS=1` and compare the two lists of
survivors. It takes hours. Does the disagreement go away?
