# What to run when

A project has 76 acceptance tests that each need a real server, run against
several server versions. Running all of that on every change is slow, so it
built a rule to run only the tests a change affects. Over its 19 commits so
far, that rule never picked a subset: it was all of them or none.

**Question:** which of all this runs on a pull request, and which waits?

## The test

The rule is itself code that decides what gets checked, so it has to fail in the
safe direction. A file it does not know about runs everything:

```bash
case "${sel:-ALL}" in
  ALL) all=true ;;      # not in the map: every test
  NONE) ;;
  ...
esac
```

Forgetting to list a new file then costs time, not coverage.

## The experiment

[terraform-provider-sonarqube](https://github.com/muratcanozdemir/terraform-provider-sonarqube)
has acceptance tests that need a real SonarQube server, run against several
versions of it. They are run in tiers:

| Tier | When | Runs |
|---|---|---|
| `pr` | a pull request | the tests the changed files map to, on the oldest and newest server |
| `main` | a push to main | every test, on the same two servers |
| `full` | weekly, and for a release | every test, on every server version |

A script picks the tests from a map of files to test names. This experiment asks
the script what it would run.

```text
{{#include ../lab/out/schedule.txt}}
```

```sh
{{#include ../lab/schedule.sh}}
```

## What makes a selection safe

A file the map does not list runs everything. Forgetting to add a new file costs
time, not coverage. A test also checks that every name in the map is a real
test, so a rename cannot quietly empty a selection.

The map can still be wrong: a file may affect a test nobody listed for it. The
tiers above bound that. The push to main runs every test, so a wrong map delays
a failure and does not hide it. And a release is refused unless a full run
passed on exactly the code being released.

## What it saved

For a change to one resource, much: 5 or 8 tests instead of 76. In this
project's history so far, nothing from selection: of 19 commits, 12 ran every
test and 7 none. No commit got a subset. Its commits are mostly large, and one
shared file or dependency update is enough to run everything.

Selection pays off for small changes. Look at what your changes are like before
building it.

## The whole book as a schedule

| Technique | Cost here | A reasonable place for it |
|---|---|---|
| Coverage, properties, metamorphic, differential | seconds to a minute | every pull request |
| Unit and contract tests | seconds | every pull request |
| Fuzzing | as long as you let it | seeds on every pull request, longer runs on a schedule |
| Concurrency | seconds when it passes, a timeout per hang | every pull request, repeated runs on a schedule |
| Integration | a server, minutes | pull requests for what changed, everything on main |
| Mutation | half an hour or more | on a schedule, or on the files that changed |
| Security of the gate | seconds | every change to the gate |
| Operational validation | a few jobs on the site | before a run, and after the site changes |

The table is a starting point for these projects, not a rule. The questions
behind it carry over: what does it cost, what does it find that nothing cheaper
finds, and how long can you afford not to know?

## What it still misses

A schedule arranges the checks you have. It adds none. Everything in the earlier
"What it still misses" sections is still missed, only on time.

## Change one thing

Add a line to the map that sends `internal/provider/common.go` to one test. Which
tier would first notice what that hides, and how long after the change?
