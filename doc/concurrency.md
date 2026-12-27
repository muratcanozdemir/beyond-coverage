# Concurrency: what if two things happen at once?

**Question:** does it still work when the steps of two operations interleave?

Every technique so far ran one operation at a time. A concurrency bug needs two,
in an order the test does not choose.

## The experiment

[data_structures](https://github.com/muratcanozdemir/data_structures) has a
lock-free stack, queue and skip list. Their tests include single-goroutine
checks, stress tests, and linearizability tests: record what every concurrent
call returned and when, then ask whether some one-at-a-time order explains it.

The script plants bugs and runs three sets of tests ten times each: the
single-goroutine tests, all tests, and all tests built with Go's race detector.
Each number is how many of the ten runs failed.

```sh
{{#include ../lab/concurrency.sh}}
```

```text
{{#include ../lab/out/concurrency.txt}}
```

## One goroutine sees nothing

No planted bug fails a single-goroutine test, in any run. Four bugs that the
concurrent tests fail on every run are invisible to a test that does one thing
at a time.

The race detector changes nothing here. These structures share memory through
atomic operations, which the detector accepts. Reading a size and then writing
it, each atomically, is not a data race. It is still wrong, and a test that
counts is what says so.

## Two rows of zeros

**Reading the value after giving the node back** looks like a use after free.
It is not one here: a retired node goes to the spare list of the goroutine that
retired it, and only that goroutine can reuse it, after it has read the value.
The change makes no difference to behaviour. It is an equivalent mutant, as in
[mutation testing](mutation.md), and only reading the code shows it.

**Not helping a slow enqueuer** is a real loss. Every answer stays correct, so
linearizability holds. What is gone is the promise that one stalled goroutine
never stops the others: now they spin until it moves. A test of results cannot
see that. It would take a test that stops a goroutine between its two steps and
requires another to finish.

## What it cost

The concurrent tests run in about a second. Writing a linearizability test
takes a recorder, a model of the structure and a checker. A bug that makes a
test hang costs the whole timeout, on every run.

## What it still misses

A test samples the orders the scheduler happens to produce. Ten failures in ten
on this machine do not promise one on another, and zero in ten proves nothing.
A model checker tries every order, of a model of the code and not the code.

## Change one thing

Set `GOMAXPROCS=1` and run the script again. Which counts drop?
