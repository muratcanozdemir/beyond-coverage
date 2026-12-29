# Evidence: what did the new test add?

A language model was asked for tests of the code in
[gated](https://github.com/muratcanozdemir/gated) that reads a package's name
and version from a file path. It wrote 18, and all passed. For many of them,
the fault they are named for was one the tests already there would have caught.

**Question:** does a new test catch a fault that the old ones miss?

## The test

Plant small faults in the code a new test runs. For each fault the new test
catches, run the old tests against the same fault. One that only the new test
catches is evidence the suite did not have before.

```text
adds evidence      it catches a fault the old tests miss
states a contract  no such fault, but it says what it guards
no evidence found  no such fault, and no stated contract
not judged         nothing could be planted in the code it runs
```

[newevidence](https://github.com/muratcanozdemir/newevidence) does this for Go.
It only reports. A test with no evidence found may still guard something the
planted faults cannot imitate, so each verdict is checked here by a second
judge: one fault per test, written by hand for what the test's name claims.

## The experiment

The subject is gated at commit `a8b8fae`. The script adds the
[18 tests](https://github.com/muratcanozdemir/beyond-coverage/blob/main/lab/evidence/trial_test.go),
asks newevidence about them, and then puts each hand-written fault to the old
tests.

```text
{{#include ../lab/out/evidence.txt}}
```

```sh
{{#include ../lab/evidence.sh}}
```

## The flag that was wrong

Twelve tests were flagged. For nine of them the old tests see the hand-written
fault too. For three they do not.

`SdistWithDashedName` asks for the name of `python-dateutil-2.8.2.tar.gz`. Split
at the first dash instead of the last and the package becomes `python`, at
version `dateutil-2.8.2`. No old test notices, and newevidence cannot plant that
fault: it changes operators, conditions and literals, not which function is
called. `CargoDashedCrate` is the same story for a crate.

So a flag means "read this test", not "delete it". The other verdict did better
here: all five tests that "add evidence" also see a hand-written fault that the
old tests miss.

## What it cost

The script takes a few minutes on this package, whose tests run in seconds and
open no connections. It is much slower where each run is slower: two changes to
a client library with a test server took about half an hour each.

## What it still misses

The tests, the hand-written faults and the tool have one author, a language
model, though the faults were written before any verdict. One of them did not
compile and was rewritten afterwards. One fault per test cannot show that a test
adds nothing.

New tests are compared with the old ones and not with each other, so two new
copies of one test would both "add evidence". And code with nothing to change,
such as a function that only calls another, is not judged.

## Change one thing

Give `SdistWithDashedName` a `// Guards:` comment that says what it protects,
and run the script again. Which line of the output changes, and should a comment
be enough?
