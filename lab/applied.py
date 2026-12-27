"""What share of generated events does the engine accept?"""

from hypothesis import HealthCheck, given, seed, settings

import lifecycle_test
import test_properties as theirs
from shiftline.engine import Engine


def share(strategy):
    counts = [0, 0]

    @seed(0)
    @settings(max_examples=1000, database=None, deadline=None, suppress_health_check=list(HealthCheck))
    @given(strategy)
    def measure(stream):
        engine = Engine()
        for event in sorted(stream, key=lambda e: e.at):
            list(engine.add(event))
        list(engine.settle())
        counts[0] += len(stream) - len(engine.rejections)
        counts[1] += len(stream)

    measure()
    return counts[0] / counts[1]


print(f"{'uniform random':<16}{share(theirs.st.lists(theirs.events, max_size=60)):>5.0%} of generated events accepted")
print(f"{'lifecycles':<16}{share(lifecycle_test.lifecycles()):>5.0%} of generated events accepted")
