"""ch10_ingestion/stream.py: idempotent micro-batch writer."""
import pyarrow as pa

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
