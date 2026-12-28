# Beyond Coverage

What passing tests have not shown: a book of experiments on real projects.

**Read the book:** <https://muratcanozdemir.github.io/beyond-coverage/>

Each chapter takes one testing technique, runs it on a project at a fixed commit,
and shows what it printed and what it still missed.

| Directory | What is in it |
|---|---|
| `doc/` | the book |
| `lab/` | the experiments, and their output in `lab/out/` |
| `tests/` | tests of the book |

```sh
make test       # Python 3.10 or newer, nothing else
make outputs    # git, uv, Go, Docker and a network connection
make mutation   # half an hour or more, and its counts differ between runs
make book       # preview it: mdBook
```

The code is [MIT](LICENSE) licensed, and the text [CC BY 4.0](LICENSE-docs).
