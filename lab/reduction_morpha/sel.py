"""pytest plugin: run only the listed tests, log each failure as it happens."""
import os
import resource
import signal

import pytest

WANTED = set(open(os.environ["SEL"]).read().splitlines()) if os.environ.get("SEL") else None
LOG = open(os.environ["LOG"], "a", buffering=1)
resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))


TIMEOUTS = []


def alarm(*_):
    TIMEOUTS.append(1)
    pytest.fail("test timed out", pytrace=False)


def pytest_collection_modifyitems(config, items):
    if WANTED is not None:
        config.hook.pytest_deselected(items=[i for i in items if i.nodeid not in WANTED])
        items[:] = [i for i in items if i.nodeid in WANTED]


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item):
    LOG.write(f"RUN {item.nodeid}\n")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(15)
    try:
        return (yield)
    finally:
        signal.alarm(0)
        if len(TIMEOUTS) >= 3:  # detected: the rest would only wait
            LOG.write("HUNG\n")
            item.session.shouldfail = "hung"


def pytest_runtest_logreport(report):
    if report.failed:
        LOG.write(f"FAIL {report.nodeid}\n")


def pytest_collectreport(report):
    if report.failed:
        LOG.write(f"FAIL <collection {report.nodeid}>\n")


def pytest_sessionfinish(session):
    LOG.write("END\n")
