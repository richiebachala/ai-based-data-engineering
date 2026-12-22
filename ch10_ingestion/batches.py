"""ch10_ingestion/batches.py: what batch size does to an Iceberg table."""
import argparse
import time

from ch10_ingestion.stream import TABLE, open_table, replay, source_rows
from scoreboard.tools import sql_rows
from setup.opspulse_generator import _iceberg_catalog


def data_files(table) -> int:
    table.refresh()
    return table.inspect.files().num_rows


def measure(rows: int, batch: int) -> dict:
    catalog = _iceberg_catalog()
    if catalog.table_exists(TABLE):          # a fresh table every run
        catalog.drop_table(TABLE)
    table = open_table()
    source = source_rows().slice(0, rows)
    seconds, start = [], time.monotonic()
    for _ in replay(table, source, batch):
        now = time.monotonic()
        seconds.append(now - start)
        start = now
    files = data_files(table)
    sql_rows(f"ALTER TABLE opspulse.{TABLE} EXECUTE optimize")
    return {"batch": batch, "commits": len(seconds), "files": files,
            "after_optimize": data_files(table),
            "commit_s": round(sum(seconds) / len(seconds), 3),
            "first_s": round(seconds[0], 3),
            "last_s": round(seconds[-1], 3),
            "rows_per_s": round(rows / sum(seconds))}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=20_000)
    p.add_argument("--batch", type=int, required=True)
    a = p.parse_args()
    print(measure(a.rows, a.batch))
