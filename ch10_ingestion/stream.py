"""ch10_ingestion/stream.py: idempotent micro-batch writer."""
import time

import pyarrow as pa

from ch10_ingestion.breaker import Open
from setup.opspulse_generator import _iceberg_catalog

KEY = ["event_id"]
TABLE = "stream.iot_telemetry_live"


def open_table():
    catalog = _iceberg_catalog()
    src = catalog.load_table("raw.iot_telemetry")
    catalog.create_namespace_if_not_exists("stream")
    return catalog.create_table_if_not_exists(
        TABLE, schema=src.schema())


def write_batch(table, batch: pa.Table) -> dict:
    """Insert rows whose event_id is new; update the rest."""
    result = table.upsert(batch, join_cols=KEY)
    return {"inserted": result.rows_inserted,
            "updated": result.rows_updated}


def source_rows() -> pa.Table:
    """The generator's telemetry, oldest first; no timestamp sorts last."""
    src = _iceberg_catalog().load_table("raw.iot_telemetry")
    return src.scan().to_arrow().sort_by(
        [("event_timestamp", "ascending")])


def replay(table, rows: pa.Table, size: int):
    """Write the rows as micro-batches of `size`, one commit each."""
    for start in range(0, rows.num_rows, size):
        yield write_batch(table, rows.slice(start, size))


def guarded(table, rows: pa.Table, size: int, breaker, log=print):
    """replay() through a breaker: wait out an outage, lose no batch."""
    for start in range(0, rows.num_rows, size):
        batch, waiting = rows.slice(start, size), False
        while True:
            try:
                yield breaker.call(write_batch, table, batch)
                break
            except Open:
                if not waiting:
                    log("breaker open: waiting for the service")
                    waiting = True
                time.sleep(breaker.cooldown)
            except Exception as e:
                log(f"fault {breaker.count}: {type(e).__name__}")
                time.sleep(1)
        if waiting:
            log("breaker closed")
