# Coverage: did we run it?

Take a library with 99% branch coverage. Delete all 463 `assert` statements
from its tests, so that they call everything and check nothing. All 436 tests
still pass, and the coverage report does not change by a line.

A suite that checks everything and one that checks nothing get the same score.

**Question:** which parts of the program did the tests execute?

## The test

Coverage counts both of these the same. Only one of them is a test:

```python
semantic_embed(frame, model="embedder", ...)     # runs the line

semantic_embed(frame, model="embedder", ...)     # runs the line, and
assert sent_model == "embedder"                  # says what it must have done
```

So coverage is worth asking one thing: what has *no* test been through? The way
to check what your own number is worth is to take the judgement out and see
whether it moves:

```python
{{#include ../lab/strip_asserts.py}}
```

## The experiment

[lattice](https://github.com/muratcanozdemir/lattice) is a Python library for
language-model operations on [Polars](https://pola.rs/) data frames. Its CI
requires 99% branch coverage. The script runs its tests, then removes every
`assert` statement from them and runs them again. A removed assertion leaves its
expression behind, so the library is called exactly as before.

```text
{{#include ../lab/out/coverage.txt}}
```

```sh
{{#include ../lab/coverage.sh}}
```

The two reports are the same. 463 assertions went, and neither the coverage nor
the number of passing tests moved.

This does not mean that the second run checks nothing. An exception still fails
a test, and `pytest.raises` and the `assert_called` methods of mocks are not
`assert` statements. It means that the report cannot tell the two suites apart.

## The two branches that did not run

`539->602` reads "from line 539, the jump to line 602 never happened". Line 539
is the retry loop in `client.py`, and 602 is the `raise` after it. The loop's
last pass always returns, raises or breaks, so it can only run out of attempts
if it makes none, with a negative `max_retries`. `132->162` in `extract.py` is
the same shape, with `max_validation_retries`.

That is what coverage is good at: it points at code no test has been through,
and someone has to decide whether that is dead code, a missing test or a missing
check on an argument.

## What it still misses

Coverage measures the tests' reach, not their judgement. The same 99% describes
a suite with 463 assertions and one with none. To measure judgement, change the
program and see whether the tests object.

## Change one thing

In `lab/coverage.sh`, add `tests/test_examples.py` to the `pytest` command after
the assertions are gone. Before running it, guess how much of lattice the
examples alone execute.
