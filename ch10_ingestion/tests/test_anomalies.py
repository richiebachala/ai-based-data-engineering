"""The profile rules: warn, error, and a key column with nulls."""
from ch10_ingestion.anomalies import anomalies


def col(name, null_pct):
    return {"name": name, "rows": 100, "distinct": 10,
            "null_pct": null_pct, "values": []}


def test_levels():
    cols = [col("ok", 0.0), col("ts", 4.0), col("half", 60.0),
            col("id", 0.5)]
    got = {a["column"]: a["level"]
           for a in anomalies("raw.t", cols, keys=("id",))}
    assert got == {"ts": "warn", "half": "error", "id": "error"}
