"""ch10_ingestion/anomalies.py: rules over a profile."""
WARN_NULL_PCT = 1.0     # any column above this is worth a look
ERROR_NULL_PCT = 50.0   # above this the load stops


def anomalies(table: str, cols: list[dict], keys=()) -> list[dict]:
    found = []
    for c in cols:
        level = None
        if c["name"] in keys and c["null_pct"] > 0:
            level, rule = "error", "key column has nulls"
        elif c["null_pct"] > ERROR_NULL_PCT:
            level, rule = "error", f"more than {ERROR_NULL_PCT}% null"
        elif c["null_pct"] > WARN_NULL_PCT:
            level, rule = "warn", f"more than {WARN_NULL_PCT}% null"
        if level:
            found.append({"table": table, "column": c["name"],
                          "level": level, "rule": rule,
                          "null_pct": c["null_pct"]})
    return found
