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
