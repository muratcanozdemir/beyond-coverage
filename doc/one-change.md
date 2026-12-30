# One change, every technique: which would have caught it?

[packaging](https://github.com/pypa/packaging) is the library that reads Python
version numbers, requirements and wheel names. At commit `914ad35` its tests
cover every line and every branch. It still merges bug fixes.

**Question:** on the code from just before a fix, with the tests of that day in
place, which technique would have noticed the bug?

## The test

A test catches a bug if it fails on the commit before the fix, passes on the fix,
and the failure is that bug. The rules were written down before anything ran:

- **Written tests** (properties, metamorphic relations, differential and fuzzing)
  come from a language model that was given the public documentation and release
  26.0, which has none of the ten fixes. It was told not to look at the
  repository, its tests or its history, and it was not told which bugs there
  were. Its files were frozen before the first run.
- **Coverage** points at a bug only if the project's tests did not run a line the
  fix changed.
- **Mutation** points at a bug only if a planted fault survives on a line the fix
  changed. It was given only the functions that hold those lines.

## The experiment

Ten fixes, picked by hand to cover different parts of the library and different
ways of going wrong:

| Fix | What was wrong |
|---|---|
| `16f5587` | `>4.1.0a2.dev1234` rejected a later development version with a `+local` label |
| `9b97201` | two equal specifier sets, one with a duplicate spelling, were not treated as equal |
| `e7f0351` | a specifier set accepted a version that one of its own parts rejects |
| `0a85b41` | printing a marker dropped parentheses and changed its meaning |
| `d8e08df` | two equal requirements hashed differently |
| `4d7875f` | a deeply nested marker raised `RecursionError` |
| `189a76d` | a trailing newline was accepted |
| `cf2cdf0` | free-threaded Python was offered wheel tags it cannot use |
| `08bb047` | part of a password containing `@` stayed in a URL |
| `2d873eb` | a Unicode line separator in a value could start a new metadata header |

```text
{{#include ../lab/out/one_change.txt}}
```

The script is
[`lab/one_change.sh`](https://github.com/muratcanozdemir/beyond-coverage/blob/main/lab/one_change.sh),
and the written tests are beside it in
[`lab/one_change/`](https://github.com/muratcanozdemir/beyond-coverage/tree/main/lab/one_change).

## Nothing that was already there

For all ten, the project's tests passed on the code with the bug, and they ran
every line the fix then changed. (For `189a76d` that line is part of a table
built on import.) Coverage had nothing to ask for.

## What the written tests caught

Two bugs, one each: a metamorphic relation (combining two sets of rules must give
the same result as writing them as one) caught `9b97201`, and fuzzing caught
`4d7875f`. The properties caught none.

The differential test reached a third. On the code before `16f5587` it failed on
exactly that bug. It still failed after the fix, on a different comparison, so
by the rule it caught nothing. A test that is already red for one reason is easy
to read past when a second one arrives.

One bug never had a chance. The writer left the removal of passwords from URLs
untested, because it could not tell from the documentation what should happen.

## What mutation pointed at

A surviving fault sat on a changed line for four bugs. Reading them, two lead
somewhere:

- **`08bb047`:** one survivor changes `split("@", 1)` to `rsplit("@", 1)`. That
  is the fix. No test could tell the two apart.
- **`cf2cdf0`:** turning `return False` into `return True` goes unnoticed, on the
  path the bug took.

The other two, `9b97201` and `e7f0351`, have survivors on changed lines that
would not have led to the bug: cached flags in one, and `<` turned into `<=`
where the two sides are already known to differ in the other.

Mutation also had a head start. It was told which functions to look at, which
nobody hunting an unknown bug would know.

## What it cost

The whole script takes about half an hour on four cores, most of it running the
project's own tests with coverage and against mutants. The four files of written
tests run in about a minute, and took the model under ten minutes to write.

## On today's code

Five of the written tests fail at `914ad35`. Four give the library a version
number of 5,000 digits and get Python's own `ValueError`. That was already
[reported](https://github.com/pypa/packaging/issues/1154), and a maintainer
called it intended. The fifth is a mistake in the test, which treats `a__` as a
valid project name.

## What it still misses

Five of the ten bugs were reached by none of the techniques, not counting
`16f5587`.

Ten bugs chosen by hand are not a sample, and one writer is not a measure of a
technique: a different one would write different tests. The model may have seen
these fixes in its training. Nothing enforced the rules it was given. Error
messages showed it a few lines of release 26.0's source, and it called the
library and read its docstrings. Integration, contracts, concurrency and
operational checks were not tried.

## Change one thing

In `lab/one_change/test_differential.py`, make the test
`test_specifier_matches_reference_near_the_boundary` skip the comparison it
still fails on after the fix. Does it now catch `16f5587`? And would you have
been allowed to make that change before you knew about the bug?
