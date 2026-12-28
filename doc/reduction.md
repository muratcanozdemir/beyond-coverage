# Reduction: what can you delete?

One test of
[sonarqube-go-client](https://github.com/muratcanozdemir/sonarqube-go-client),
`TestDoErrors`, took over a second, most of the library's whole run. It never
turned retries off, so two of its cases sat through the real backoff. Both
behaviours were already tested elsewhere, with retries that wait milliseconds.

The suite passed and covered every line, so nothing pointed at it.

**Question:** what can be merged or removed without the suite noticing less, and
how would we know?

## The test

Coverage cannot answer this. It can stay at 100% while the assertions that
mattered are deleted. So plant faults, and run each one against the suite before
and after the change:

```python
before = [verdict(fault) for fault in faults]
subprocess.run(["git", "apply", patch], check=True)
after = [verdict(fault) for fault in faults]
```

A reduction is acceptable if nothing noticed before goes unnoticed after. The
hand-written faults were fixed before the patch was written, so they could not
shape what it removed.

What to remove is a separate question, answered by reading. Two tests are
duplicates when they guard the same contract:

- "a truncated body is an error" was in `TestDoErrors` and in
  `TestReadBodyError`;
- "an unreachable server is an error" was in `TestDoErrors` and in
  `TestRetryNetworkErrorsAndCancellation`.

Catching the same faults is not enough to call two tests duplicates. It only says
the faults tried so far do not tell them apart.

## The experiment

The subject is at commit `7bb6198`. The patch removes the two duplicates and two
assertions that no fault in the client could fail, turns repeated setups into two
tables that keep their expected values in view, and serves the generated endpoint
cases from one test server where there had been one for each.

```text
{{#include ../lab/out/reduction.txt}}
```

```sh
{{#include ../lab/reduction.sh}}
```

The script that plants the faults is
[`lab/reduction.py`](https://github.com/muratcanozdemir/beyond-coverage/blob/main/lab/reduction.py).

Both suites notice the same faults. The new one is much cheaper to run, but not
much smaller: 14 lines net. This suite had very little to remove, and a reduction
that promised more would have had to give something up.

The list of faults that pass is the larger result. With every line covered, both
suites let `PATCH` be replayed, drop `false` and `0` parameters, and take a 3xx
for success. Removing tests was never going to be this suite's problem.

Reading the code for this turned up defects that no planted fault stood for, among
them a redirect that turned a `POST` into an empty `GET` reported as success, and
a password printed in an error. A fix is proposed in
[a separate pull request](https://github.com/muratcanozdemir/sonarqube-go-client/pull/16).

## What it still misses

"Nothing was lost" means nothing among these faults. They are a sample, written
by the same author as the patch. The faults in generated code are swallowed
errors only, 20 of them. The integration tests, which need a running server, took
no part.

## Change one thing

Delete the `POST is replayed after 429` row from the patched
`TestRetryIdempotentAndThrottled` and run the faults again. Does any result
change, and would coverage have told you?
