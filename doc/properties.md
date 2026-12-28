# Properties: what must always hold?

Two couriers accept the same food order in the same second. Who gets it should
not depend on which message happened to arrive first. In
[shiftline](https://github.com/muratcanozdemir/shiftline), remove the one line
that sorts events of the same instant, and it does. The tests pass, and the
line is [covered](introduction.md).

**Question:** can the tests make up the inputs, and check something true of every
one of them?

## The test

An example test states one input and one answer. A property states a rule, and
a library generates inputs trying to break it, then shrinks what it finds. This
is shiftline's rule that arrival order must not matter:

```python
@given(st.lists(events, max_size=40, unique=True), st.data())
def test_arrival_order_within_lateness_does_not_matter(stream, data):
    delayed = [
        (e.at + timedelta(seconds=data.draw(st.integers(0, 10))), number, e)
        for number, e in enumerate(stream)
    ]
    shuffled = [e for *_, e in sorted(delayed)]
    in_order = sorted(stream, key=lambda e: e.at)
    assert list(build(shuffled, LATENESS)) == list(build(in_order, LATENESS))
```

No expected output is written anywhere. The rule was right, and it still missed
the bug in all ten runs, because of what `events` generates. That is the lesson
below: the generator is part of the test.

Once a property has shown where a bug can hide, pin it with an example that
fails every time. shiftline now has one:

```python
@pytest.mark.parametrize("couriers", [("a", "b"), ("b", "a")])
def test_events_at_one_instant_do_not_depend_on_arrival_order(couriers):
    ...  # both couriers go online, one order is placed and accepted,
         # and both take it at minute 3
    assert engine.orders["o1"].courier_id == "a"
```

## The experiment

[shiftline](https://github.com/muratcanozdemir/shiftline) is a set of state
machines for food orders. Events reach it late, out of order and repeated, from
users, restaurants and couriers. It has example tests, and two
[Hypothesis](https://hypothesis.readthedocs.io/) properties over random events:

- arrival order, within the allowed lateness, does not change the result;
- each order's states follow one another as the transition table allows.

The script plants eight bugs in the engine, one at a time, and runs the example
tests and the properties against each.

The planted bugs:

```sh
{{#include ../lab/shiftline_bugs.sh}}
```

```text
{{#include ../lab/out/properties.txt}}
```

```sh
{{#include ../lab/properties.sh}}
```

Under `examples`, `fails` is the good answer in every row but the first: the
tests noticed the bug. A property draws different inputs each time, so the other
two columns say in how many of ten seeded runs it noticed.

## Random inputs, mostly refused

The properties missed most of what the examples caught. The first two lines say
part of why. When events are drawn uniformly at random, the engine accepts 13%
of them: an order is delivered before anyone placed it, by a courier who never
went online. The properties were mostly testing refusal.

The third column runs **the same two properties** on streams built from order
lifecycles, with stray events mixed in:

```python
{{#include ../lab/lifecycle_test.py}}
```

84% of those events are accepted, and a bug that nothing else found now fails
some of the time: events at one instant applied in the order they arrived. It
needs two events at the same instant that only make sense in one order, which
uniform noise rarely produces. Four runs in ten is not a test to rely on, but it
is a test that can find it.

It is not simply better. Two bugs that the uniform streams catch every time get
past the lifecycles every time. The generator decides which situations are
reached, and a test suite can use both.

## What it still misses

Neither generator helps with "anybody can move an order". Neither property
says anything about who may move one, so a stream in which the wrong restaurant
accepts looks fine to both. The generator decides what is reached; the property
decides what is judged.

"A late event is accepted after its time" passes everything. That check only
matters after `settle()`, which the properties never call.

A property test that passes once has passed for those inputs. Where a row reads
4/10, a single run in CI would more often than not say all is well.

A property also needs a rule that is true of *every* input, and those are not
always easy to think of. The next chapter is about one place to find them.

shiftline has since gained tests for both of these. The table shows the commit
before them.

## Change one thing

Add a property to `lab/lifecycle_test.py`: every state change of an order was
caused by an event from its own user, restaurant or courier. Which rows change?
