"""replay() writes one upsert per batch of `size` rows."""
import pyarrow as pa

from ch10_ingestion.stream import replay


class FakeTable:
    def __init__(self):
        self.sizes = []

    def upsert(self, batch, join_cols):
        self.sizes.append(batch.num_rows)

        class R:
            rows_inserted, rows_updated = batch.num_rows, 0
        return R()


def test_batches():
    t = FakeTable()
    rows = pa.table({"event_id": list(range(25))})
    out = list(replay(t, rows, 10))
    assert t.sizes == [10, 10, 5]
    assert [o["inserted"] for o in out] == [10, 10, 5]


def test_guarded_waits_out_an_outage(monkeypatch):
    from ch10_ingestion import breaker as B, stream

    clock = {"t": 0.0}
    monkeypatch.setattr(B.time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(stream.time, "sleep",
                        lambda s: clock.__setitem__("t", clock["t"] + s))
    fails = {"left": 4}                  # 3 faults open it, probe fails

    class Flaky(FakeTable):
        def upsert(self, batch, join_cols):
            if fails["left"]:
                fails["left"] -= 1
                raise ConnectionError("polaris down")
            return super().upsert(batch, join_cols)

    t, lines = Flaky(), []
    rows = pa.table({"event_id": list(range(25))})
    out = list(stream.guarded(t, rows, 10, B.Breaker(3, 30), lines.append))
    assert t.sizes == [10, 10, 5]        # every batch landed once
    assert len(out) == 3
    assert lines.count("breaker open: waiting for the service") == 1
    assert lines[-1] == "breaker closed"
