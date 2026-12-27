"""shiftline's own two properties, fed streams that mostly make sense."""

from datetime import timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

import test_properties as theirs
from shiftline.engine import Engine
from shiftline.model import Event, Kind

K = Kind
# What happens to one order, as (who does it, what).
PATHS = [
    "u:PLACE r:ACCEPT c:TAKE_ORDER c:ARRIVE_RESTAURANT c:PICK_UP c:ARRIVE_DOOR c:DELIVER",
    "u:PLACE r:ACCEPT c:TAKE_ORDER c:ARRIVE_RESTAURANT c:PICK_UP c:ARRIVE_DOOR c:DELIVER u:SEND_BACK r:REFUND",
    "u:PLACE r:ACCEPT c:TAKE_ORDER u:CANCEL r:REFUSE_REFUND",
    "u:PLACE r:DENY",
]


@st.composite
def lifecycles(draw):
    """Two couriers and up to three orders, interleaved, plus a few stray events."""
    queues = [[("c", "a", K.GO_ONLINE, None)], [("c", "b", K.GO_ONLINE, None)]]
    for number in range(draw(st.integers(1, 3))):
        order, courier = f"o{number}", draw(st.sampled_from("ab"))
        steps = (step.split(":") for step in draw(st.sampled_from(PATHS)).split())
        queues.append([(who, courier if who == "c" else who, K[what], order) for who, what in steps])
    stream, second = [], 0
    while any(queues):
        queue = draw(st.sampled_from([q for q in queues if q]))
        _, actor, kind, order = queue.pop(0)
        second += draw(st.integers(0, 4))  # 0: at the same instant as the last one
        stream.append(Event(kind, actor, theirs.T0 + timedelta(seconds=second), order, "r"))
    for _ in range(draw(st.integers(0, 4))):
        stray = draw(theirs.events)
        at = theirs.T0 + timedelta(seconds=draw(st.integers(0, second)))
        stream.append(Event(stray.kind, stray.actor_id, at, stray.order_id, "r"))
    return list(dict.fromkeys(stream))


def properties_of(test, *strategies):
    return settings(max_examples=300, deadline=None)(given(*strategies)(test.hypothesis.inner_test))


test_arrival_order = properties_of(
    theirs.test_arrival_order_within_lateness_does_not_matter, lifecycles(), st.data()
)
test_tables = properties_of(
    theirs.test_segments_are_ordered_and_order_moves_follow_the_table, lifecycles()
)
