"""ch11_self_healing/sql.py: the statements opspulse-ops may run.

The server builds every statement here from a change request; nothing
the model writes is executed as SQL.
"""
import datetime as dt
import os

CATALOG = "opspulse"
LANDING = "raw_landing"
TARGETS = {"raw.iot_telemetry"}
# The agent names raw tables; on a drill the server writes the drill
# namespace, as the data server reads it (OPSPULSE_RAW_SCHEMA).
RAW = os.environ.get("OPSPULSE_RAW_SCHEMA", "raw")


def table(target: str) -> str:
    schema, name = target.split(".")
    return f"{CATALOG}.{RAW if schema == 'raw' else schema}.{name}"
COLS = "event_id, device_id, customer_id, metric, value, event_timestamp"


def _days(days: list[str]) -> str:
    # date.fromisoformat rejects anything that is not a plain ISO day
    return ", ".join(f"DATE '{dt.date.fromisoformat(d)}'" for d in days)


def backfill(target: str, days: list[str]) -> str:
    """MERGE the missing days from the landing namespace, on event_id."""
    name = target.split(".")[-1]
    return f"""MERGE INTO {table(target)} AS t
USING (
    SELECT event_id, device_id, customer_id, metric, value,
           event_timestamp
    FROM {CATALOG}.{LANDING}.{name}
    WHERE CAST(event_timestamp AS date)
          IN ({_days(days)})
) AS s
ON t.event_id = s.event_id
WHEN NOT MATCHED THEN INSERT
    ({COLS})
    VALUES (s.event_id, s.device_id, s.customer_id, s.metric, s.value,
            s.event_timestamp)"""


def current_snapshot(cur, target: str) -> int:
    """The snapshot the table's main branch points at. After a rollback
    that is not the newest row in $snapshots."""
    cat, schema, name = table(target).split(".")
    cur.execute(f'SELECT snapshot_id FROM {cat}.{schema}."{name}'
                "$refs\" WHERE name = 'main'")
    return cur.fetchall()[0][0]


def rows_on(cur, target: str, days: list[str],
            version: int | None = None) -> int:
    """Rows on the given days, now or as of a snapshot."""
    at = f" FOR VERSION AS OF {int(version)}" if version else ""
    cur.execute(f"SELECT count(*) FROM {table(target)}{at} "
                f"WHERE CAST(event_timestamp AS date) IN ({_days(days)})")
    return cur.fetchall()[0][0]
