"""Relations between two runs of shiftline. No run needs a known right answer."""

from collections import Counter
from dataclasses import replace
from datetime import timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

import test_properties as theirs
from lifecycle_test import lifecycles
from shiftline.engine import build
from shiftline.model import ACTOR_OF, Actor, Event, Kind

streams = st.one_of(lifecycles(), st.lists(theirs.events, max_size=40, unique=True))
relation = settings(max_examples=600, deadline=None, database=None)


def run(stream):
    return list(build(sorted(stream, key=lambda e: e.at)))


@relation
@given(streams, st.integers(1, 100_000))
def test_shifting_time_shifts_the_segments(stream, seconds):
    by = timedelta(seconds=seconds)
    moved = run([replace(e, at=e.at + by) for e in stream])
    assert moved == [
        replace(s, start=s.start + by, end=None if s.end is None else s.end + by) for s in run(stream)
    ]


@relation
@given(streams, st.data())
def test_repeating_events_changes_nothing(stream, data):
    repeats = data.draw(st.lists(st.sampled_from(stream), max_size=5)) if stream else []
    assert run(stream + repeats) == run(stream)


@relation
@given(streams)
def test_swapping_the_two_couriers_swaps_their_segments(stream):
    other = {"a": "b", "b": "a"}
    swapped = run(
        [replace(e, actor_id=other[e.actor_id]) if ACTOR_OF[e.kind] is Actor.COURIER and e.actor_id in other else e for e in stream]
    )
    assert Counter(swapped) == Counter(
        replace(s, subject_id=other.get(s.subject_id, s.subject_id)) for s in run(stream)
    )


@relation
@given(streams, st.integers(0, 120))
def test_an_unrelated_order_changes_nothing_else(stream, second):
    # No later than the last event: flush() ends open courier segments at that time.
    at = min(theirs.T0 + timedelta(seconds=second), max((e.at for e in stream), default=theirs.T0))
    stranger = Event(Kind.PLACE, "stranger", at, "unrelated", "elsewhere")
    with_it = [s for s in run([*stream, stranger]) if s.subject_id != "unrelated"]
    assert Counter(with_it) == Counter(run(stream))


@relation
@given(streams, st.data())
def test_order_within_an_instant_does_not_matter(stream, data):
    assert run(data.draw(st.permutations(stream))) == run(stream)


@relation
@given(streams, st.data())
def test_an_impostor_changes_nothing(stream, data):
    theirs_to_move = [e for e in stream if e.order_id and ACTOR_OF[e.kind] is not Actor.COURIER]
    if theirs_to_move:
        real = data.draw(st.sampled_from(theirs_to_move))
        kind = data.draw(st.sampled_from([Kind.ACCEPT, Kind.DENY, Kind.CANCEL, Kind.SEND_BACK, Kind.REFUND]))
        fake = replace(real, kind=kind, actor_id="impostor")
        assert run([*stream, fake]) == run(stream)
