# Security: what if someone is trying?

**Question:** what gets through when the input is chosen by an opponent?

The earlier chapters look for mistakes. An attacker does not make mistakes at
random: they read the code and go where it does not look.

## The experiment

[gated](https://github.com/muratcanozdemir/gated) watches the directories
package managers download into, scans what appears there, and removes what its
policy denies. It has tests that say its rules deny what they should. The
attacker's question comes before any rule: what can I send that is never put to
them?

A file is judged only if the daemon notices it and can tell which package it is,
and it decides both from the file's name. The script copies gated's naming rules
into an empty module and hands them names. No package, malicious or otherwise,
is involved, and nothing third-party is built.

```sh
{{#include ../lab/security.sh}}
```

```go
{{#include ../lab/security_test.go}}
```

```text
{{#include ../lab/out/security.txt}}
```

## Before the policy

pip accepts source distributions as `.tar.gz`, `.zip`, `.tar.bz2` and `.tar.xz`.
One of the four is scanned. A `.zip` is noticed, cannot be named, and is allowed.
The other two are not on the list of file types to look at.

Whether a given install leaves such a file under such a name depends on the
package manager and its cache layout, which this script does not exercise. What
it shows is that the gate's answer depends on a name, and whoever publishes a
package chooses its format.

No test of the rules finds this. Every rule can be right and never be asked.

## When the check itself fails

The daemon allows a package in four more places, listed at the end of the
output: when it cannot tell what the file is, when the scan fails, when the
policy cannot be evaluated, and when a verdict does not arrive in time. That
keeps builds working when something is broken. It also means that an attacker
who can make a scan fail does not need to get past the policy.

Running a scanner and testing the gate are different activities. The scanner
asks whether this package is known to be bad. The test above asks whether the
gate holds.

## What it cost

Little: a table of hostile names runs in seconds. Choosing them takes reading
the code as someone who wants to get around it.

## What it still misses

Only the attacks somebody thought of. This one says nothing about the policy's
own rules, or about the gate's other edges: the race between unpacking and
removal, a cache it does not watch, a build script that has already run.

## Change one thing

Add `.bz2` and `.xz` to the list in `isArtifactFile`, in your copy. Do the two
rows become `scanned`, or something else?
