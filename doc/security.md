# Security: what if someone is trying?

**Question:** what gets through when the input is chosen by an opponent?

The earlier chapters look for mistakes. An attacker does not make mistakes at
random: they read the rules and go where the rules are not.

## The experiment

[gated](https://github.com/muratcanozdemir/gated) checks packages as package
managers download them, and removes the ones its policy denies. Its policy has
its own tests, which say that each rule fires. The attacker's question is the
other one: what can I send that no rule fires on?

The script describes packages as a scan would report them and asks the policy.
No real package, malicious or otherwise, is involved.

```sh
{{#include ../lab/security.sh}}
```

```go
{{#include ../lab/security_test.go}}
```

```text
{{#include ../lab/out/security.txt}}
```

## Each rule has an edge

A typosquat one edit from a popular name is denied; two edits is not, and neither
is a plausible prefix. Fifteen medium vulnerabilities pass, by a limit that has
to be set somewhere. A package nobody has reported yet, with a license and no
known vulnerability, passes every rule. No list of known bad things can stop it.

## When the check itself fails

The policy denies a critical vulnerability. It can only deny one that the scanner
reports. If the scanner fails, the list is empty, and the package is allowed
unless `require_clean_scan` is on. It is off as shipped.

The daemon has the same choice in four more places, listed at the end of the
output, and allows each time. That keeps builds working when a scanner is
broken. It also means that an attacker who can make a scan fail, with an archive
the scanner cannot read or one too large to finish in time, does not need to get
past the policy. This script does not build such an archive.

Scanning for known problems and testing the gate are different activities. The
scanner asks whether this package is known to be bad. The test above asks whether
the gate holds.

## What it cost

Little: a table of hostile inputs runs in seconds. Choosing the inputs takes
reading the rules as someone who wants to break them.

## What it still misses

Only the attacks somebody thought of. The daemon can also be attacked around the
policy: the race between unpacking and removal, a cache it does not watch, a
build script that has already run.

## Change one thing

Set `max_total_vulnerabilities` to 14 in a copy of the policy. Which row changes,
and which real packages would you now be unable to install?
