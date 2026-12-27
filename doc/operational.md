# Operational validation: does it work where it runs?

**Question:** is the place the code will run in the place the code assumes?

Every test so far judged code. Code that passes them all still fails on a site
where a directory is not shared or a limit is lower than the request. Those are
not bugs, and no test of the code can find them. The thing under test is now the
environment.

## The experiment

[nf-doctor](https://github.com/muratcanozdemir/nf-doctor) has a `preflight`
command that checks a Slurm cluster before a Nextflow pipeline runs on it. Two
things are on show here, and they are different: nf-doctor's **tests**, which
check its code against a stand-in for Slurm, and its **preflight**, which checks
a real site.

The script builds a cluster of two containers, a submit host and a compute node
with one shared volume, then breaks the site in one way after another.

```sh
{{#include ../lab/operational.sh}}
```

The site itself is small:

```text
{{#include ../lab/slurm/slurm.conf}}
```

```text
{{#include ../lab/out/operational.txt}}
```

## The tests cannot know

nf-doctor's tests pass, and would pass against any of these sites, because none
of them reaches a site. Preflight runs on the site and asks it: it has Slurm
judge the request without running it, then sends a short job to the node to look
around.

The second case is the one people meet. A directory on the submit host looks
perfectly good from the submit host. Only a job on another machine finds that it
is not there.

## The site has the last word

The third case was written as a fault: `TMPDIR` points at a directory that only
the submit host has. Preflight reports it writable, and it is right. Slurm
creates a missing `TMPDIR` on the node. The expectation was wrong, and only
running on a real scheduler said so.

## What it cost

A cluster, even a toy one: two containers, a few minutes to build, and most of
the effort of this chapter went into getting `slurmd` to start in a container.
On a real site the cost is a few short jobs in the queue.

## What it still misses

The check holds at the moment it runs, on the nodes it happened to get. The
site can change an hour later, and the next node can differ. A drained node is
reported here as a request that cannot be satisfied, which is true and not very
helpful: a check is only as clear as what the system tells it.

## Change one thing

Mount the shared volume read-only on the compute node. Which check fails, and
does the submit host notice anything?
