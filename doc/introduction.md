# Introduction

Coverage says which lines your tests ran. It is easy to read it as saying which
lines work.

Here are seven things that passing test suites did not see, in six real
projects. For each one, coverage was asked whether the tests had run the line in
question:

```text
{{#include ../lab/out/covered.txt}}
```

Every line was run. No coverage target, at any percentage, would have asked for
one more test. The last one is not a planted bug: a package gate that never
looked at some of the formats it was there to check
([the security chapter](security.md)).

This book is about testing *more*, in the sense of testing differently: other
inputs, other judges, other places. Coverage tells you what you have not tried
at all. It cannot tell you that what you tried was enough.

More tests are not always better tests, so [one chapter](reduction.md) asks
what can be deleted without the suite noticing less, and [another](evidence.md)
what a new test added.

The table comes from
[`lab/covered.sh`](https://github.com/muratcanozdemir/beyond-coverage/blob/main/lab/covered.sh).
Six of its bugs were planted, to have a known answer to test a technique
against. The chapters say which is which.

Each chapter starts with something that got through, shows the test that stops
it and what that cost, and runs it on a real project at a fixed commit. A
chapter ends with what the technique still misses, which is where the next one
starts.

The experiments are shell scripts in
[`lab/`](https://github.com/muratcanozdemir/beyond-coverage/tree/main/lab).
Each one clones its project, so you need `git` and a network connection, and
depending on the chapter [`uv`](https://docs.astral.sh/uv/), Go or Docker:

```sh
lab/coverage.sh
```

The projects are the author's own, which makes their gaps fair to publish. The
exception is [the last chapter](one-change.md): it uses someone else's library,
and only bugs that have already been fixed there.
