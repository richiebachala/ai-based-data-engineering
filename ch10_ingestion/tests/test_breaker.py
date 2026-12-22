"""Breaker: opens after 3 faults, refuses calls, probes, closes."""
import pytest

from ch10_ingestion import breaker as B


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def down():
    raise ConnectionError("trino down")


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(B.time, "monotonic", c)
    return c


def test_opens_after_three_faults_then_closes(clock):
    b = B.Breaker(faults=3, cooldown=30)
    for _ in range(3):
        with pytest.raises(ConnectionError):
            b.call(down)
    with pytest.raises(B.Open):          # not attempted
        b.call(lambda: "ok")
    clock.t = 29.9
    with pytest.raises(B.Open):
        b.call(lambda: "ok")
    clock.t = 30.0                       # half-open: one probe
    assert b.call(lambda: "ok") == "ok"
    assert (b.count, b.opened_at) == (0, None)


def test_failed_probe_reopens(clock):
    b = B.Breaker(faults=3, cooldown=30)
    for _ in range(3):
        with pytest.raises(ConnectionError):
            b.call(down)
    clock.t = 31
    with pytest.raises(ConnectionError):
        b.call(down)
    assert b.opened_at == 31
    with pytest.raises(B.Open):
        b.call(lambda: "ok")


def test_success_resets_count(clock):
    b = B.Breaker(faults=3)
    for _ in range(2):
        with pytest.raises(ConnectionError):
            b.call(down)
    b.call(lambda: None)
    with pytest.raises(ConnectionError):
        b.call(down)
    assert b.opened_at is None
