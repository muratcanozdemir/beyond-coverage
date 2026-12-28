# Metamorphic relations: how should outputs relate?

Someone who is not a restaurant's owner accepts its order. What should the
output be? Working out every segment of every courier and order by hand is not
something anyone will do for a random stream. But one thing is certain: it
should be **the same as if the stranger had said nothing**.

**Question:** if the right answer for an input is unknown, what is still known
about the answers to two related inputs?

## The test

Run the program twice, on an input and on a changed copy, and compare:

```python
@given(streams, st.data())
def test_order_within_an_instant_does_not_matter(stream, data):
    assert run(data.draw(st.permutations(stream))) == run(stream)
```

```python
    fake = replace(real, kind=kind, actor_id="impostor")
    assert run([*stream, fake]) == run(stream)
```

Each is one line of judgement. The work is in choosing the change: it has to be
one whose effect you know exactly, and one that a plausible mistake would
betray.

## The experiment

The subject is [shiftline](properties.md) again, with the same planted bugs.
Six relations, each between the output for a stream and for a changed copy of
it:

| Relation | Change to the stream | Expected output |
|---|---|---|
| shift | every time moved by the same amount | moved by that amount |
| repeat | some events sent twice | the same |
| swap | the two couriers trade names | the same, names traded |
| unrelated | an order nobody else touches | unchanged for everyone else |
| reorder | events at one instant permuted | the same |
| impostor | a stranger tries to move an order | the same |

```python
{{#include ../lab/metamorphic_test.py}}
```

```text
{{#include ../lab/out/metamorphic.txt}}
```

`holds` for the first row is what a correct relation should say. In the other
rows, `breaks` means the relation caught the bug.

## A relation can be wrong too

The first versions of two relations failed on shiftline as it is, and in both
the mistake was in the relation:

- **swap** renamed every `a` and `b`, including a user and a restaurant that
  happened to use those ids. Only courier events may be renamed.
- **unrelated** added its order at any time. If that was after the last event,
  `flush` closed the couriers' open segments later, because it ends them at the
  last event time. The order was not unrelated to the clock.

A failing relation is a question, not yet a bug. The second answer is also
something a user of shiftline might want to know.

## General relations, no bugs

The first four relations are the ones that come to mind for any stream
processor, and they caught none of the eight bugs. The last two were written
with particular mistakes in mind, and each caught the one it was aimed at. They
were also written after the bugs were planted, so this is no measure of what
they would find unprompted.

## What it still misses

A relation compares the program with itself. A bug that treats both runs alike,
such as a late event accepted in each, satisfies every relation. To catch that,
something outside the program has to say what is right.

## Change one thing

In the unrelated relation, remove the `min` so that the new order may come last.
Run `lab/metamorphic.sh` and read the failing case Hypothesis reports.
