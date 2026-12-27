"""Collector keeps statements Trino expires and flags lost history."""
from unittest import mock

from ch09_coding_agents.audit_writes import Collector


def fake(history_late: list[bool], batches: list[list[tuple]]):
    calls = iter(x for pair in zip(history_late, batches)
                 for x in ([[pair[0]]], pair[1]))

    def sql_rows(_q):
        return None, next(calls)
    return sql_rows


def test_keeps_expired_statements():
    rows1 = [("q1", "2026-12-27 01:00:01", "create table s_agent.a as select 1")]
    rows2 = [("q2", "2026-12-27 01:01:01", "drop table staging.b")]
    with mock.patch("scoreboard.tools.sql_rows",
                    fake([False, False], [rows1, rows2])):
        c = Collector("2026-12-27 01:00:00")
        c.poll()
        c.poll()          # q1 has left the history; q2 is new
    assert [q for _, q in sorted(c.seen.values())] == [
        "create table s_agent.a as select 1", "drop table staging.b"]
    assert c.truncated is False


def test_flags_gap_between_polls():
    with mock.patch("scoreboard.tools.sql_rows",
                    fake([False, True], [[], []])):
        c = Collector("2026-12-27 01:00:00")
        c.poll()
        c.poll()
    assert c.truncated is True


def test_poll_error_is_counted():
    with mock.patch("scoreboard.tools.sql_rows", side_effect=OSError):
        c = Collector("2026-12-27 01:00:00")
        c.poll()
    assert c.errors == 1 and c.seen == {}


def test_start_and_finish():
    """finish() stops the thread and joins it (Thread has its own _stop
    on Python 3.11, so the event must not be called that)."""
    row = [("q1", "2026-12-27 01:00:01", "select 1")]
    with mock.patch("scoreboard.tools.sql_rows",
                    side_effect=lambda q: (None, [[False]])
                    if "coalesce" in q else (None, row)):
        c = Collector("2026-12-27 01:00:00", every=0.05)
        c.start()
        statements = c.finish()
    assert statements == ["select 1"] and not c.is_alive()
