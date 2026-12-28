# Security: the package the gate never looked at

[gated](https://github.com/muratcanozdemir/gated) is a package gate. It watches
the directories that package managers download into, scans what appears there,
and removes what its policy denies. A known-vulnerable package published as
`something-1.0.tar.gz` was scanned and judged.

A file named `something-1.0.tar.xz` in the same directory was not. Nothing was
denied and nothing was logged: the gate never looked at it. `pip` installs
either format.

The policy was not wrong, and it had tests. It was never asked.

**Question:** what gets through when the input is chosen by an opponent?

## Who chooses the input

The person writing a feature picks inputs that the feature is for. `.tar.gz` is
what nearly every Python source package uses, so it is what gets written and
what gets tested.

An attacker is not limited to what is usual. They choose from everything the
*other* program will accept, and here that program is `pip`: it decides what
gets installed. So the test should not ask "does the gate handle our formats?"
It should ask "does the gate handle every format the installer does?", and take
the list from the installer.

## The test

```go
{{#include ../lab/security_test.go}}
```

Three things make it a security test and not one more unit test:

- **The list is the other side's.** It is copied from `pip`, not from gated. A
  list built from gated's own code can only agree with that code.
- **It asks about the outcome.** A file has to be looked at *and* named, or it
  is never scanned. Checking only one of the two would pass a `.zip`, which was
  noticed, could not be named, and was allowed.
- **It needs no malicious package.** Only file names go in. It runs in
  milliseconds.

## The experiment

The same test against gated at three points in its history:

```text
{{#include ../lab/out/security.txt}}
```

```sh
{{#include ../lab/security.sh}}
```

## The fix that was not enough

The middle block is the part to remember. The first fix
([#43](https://github.com/muratcanozdemir/gated/pull/43)) added the formats its
author could think of, with tests for each. The tests passed. `pip` accepts five
more.

That fix had the same flaw as the code it repaired: both lists came from
someone's memory. Only copying `pip`'s list exposed it, and
[#45](https://github.com/muratcanozdemir/gated/pull/45) follows it.

It is still a copy. A new `pip` release can add a format, and this test will go
on passing until someone compares the two again.

## When the check itself fails

The second half of the output is a different hole with the same cause. The
daemon allows a package when it cannot tell what the file is, when the scan
fails, when the policy cannot be evaluated, and when a verdict does not arrive
in time.

That is a choice: a broken scanner does not stop every build. It also means that
whoever can make a scan fail does not need to get past the policy. A test cannot
say whether the trade is right. It can make sure it was made on purpose.

## What it cost

One short test, and the time to read `pip`'s source. The expensive part is the
idea: looking at your own program as someone who wants to get around it.

## What it still misses

The test judges names. It does not install anything, so it does not show that a
given file reaches a watched directory under that name; that depends on the
package manager and its cache. `pip` also recognises some archives by their
content, which no list of names covers. And it says nothing about the gate's
other edges: the moment between unpacking and removal, a cache nobody watches, a
build script that has already run.

## Change one thing

Add `".egg"` to the list: gated looks at such files. Before running it, decide
whether the test will pass, and then whether `pip` belongs in the answer.
