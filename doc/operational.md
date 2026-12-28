# Operational validation: does it work where it runs?

A pipeline's work directory is on the submit host's own disk. The code is
correct, every test passes, and every job will fail, because the compute nodes
cannot see that directory. From the submit host it looks perfectly fine.

**Question:** is the place the code will run in the place the code assumes?

## The test

Ask from where the work will happen. nf-doctor's `preflight` sends a short job
to a compute node, and the job looks around:

```sh
check_dir() {
  if [ ! -d "$2" ]; then echo "FAIL|$1 $2 does not exist on this node"
  elif f=$(mktemp "$2/.nfd.XXXXXX" 2>/dev/null); then rm -f "$f"; echo "OK|$1 $2 is writable"
  else echo "FAIL|$1 $2 is not writable"; fi
}
check_dir "work directory" "$1"
check_dir "TMPDIR" "${TMPDIR:-/tmp}"
```

It writes a file instead of reading permissions, because the only answer that
counts is whether writing works, there, as that user.

## The experiment

[nf-doctor](https://github.com/muratcanozdemir/nf-doctor) has a `preflight`
command that checks a Slurm cluster before a Nextflow pipeline runs on it. Two
things are on show here, and they are different: nf-doctor's **tests**, which
check its code against a stand-in for Slurm, and its **preflight**, which checks
a real site.

The script builds a cluster of two containers, a submit host and a compute node
with one shared volume, then breaks the site in one way after another.

The site itself is small:

```text
{{#include ../lab/slurm/slurm.conf}}
```

```sh
{{#include ../lab/operational.sh}}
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
