# Introduction

A passing test suite says that nothing it checked went wrong. This book is about
the rest: what was not run, not checked, not tried and not deployed.

Each chapter takes one technique, runs it on a real project at a fixed commit,
and shows what it printed. A chapter ends with what the technique still misses,
which is where the next one starts.

The experiments are shell scripts in
[`lab/`](https://github.com/muratcanozdemir/beyond-coverage/tree/main/lab).
Each one clones its project, so you need `git` and a network connection, and
depending on the chapter [`uv`](https://docs.astral.sh/uv/), Go or Docker:

```sh
lab/coverage.sh
```

The projects are the author's own. That makes their gaps fair to publish.
