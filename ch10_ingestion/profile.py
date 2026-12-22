"""ch10_ingestion/profile.py: one query profiles a table."""
from scoreboard.tools import sql_rows

TEXT_MAX = 10  # list the values of columns with this few


def columns_of(table: str) -> list[str]:
    schema, name = table.split(".")
    _, rows = sql_rows(
        "SELECT column_name FROM opspulse.information_schema.columns "
        f"WHERE table_schema = '{schema}' AND table_name = '{name}' "
        "ORDER BY ordinal_position")
    return [r[0] for r in rows]


def profile(table: str) -> list[dict]:
    cols = columns_of(table)
    sql = " UNION ALL ".join(
        f"SELECT '{c}', count(*), count_if(\"{c}\" IS NULL), "
        f"count(DISTINCT \"{c}\") FROM opspulse.{table}" for c in cols)
    _, rows = sql_rows(sql)  # UNION ALL keeps no order: restore it
    out = []
    for name, n, nulls, distinct in sorted(
            rows, key=lambda r: cols.index(r[0])):
        values = []
        if distinct <= TEXT_MAX:
            _, vals = sql_rows(
                f'SELECT DISTINCT "{name}" FROM opspulse.{table} '
                f'WHERE "{name}" IS NOT NULL')
            values = [v[0] for v in vals]
        out.append({"name": name, "rows": n, "distinct": distinct,
                    "null_pct": round(100 * nulls / n, 2),
                    "values": values})
    return out


if __name__ == "__main__":  # python -m ch10_ingestion.profile TABLE KEY..
    import sys
    from ch10_ingestion.anomalies import anomalies
    table, keys = sys.argv[1], sys.argv[2:]
    cols = profile(table)
    print(f"{'column':16} {'rows':>7} {'distinct':>8} {'null_pct':>8}")
    for c in cols:
        print(f"{c['name']:16} {c['rows']:7} {c['distinct']:8} "
              f"{c['null_pct']:8}")
    for a in anomalies(table, cols, keys):
        print(f"{a['level'].upper()} {a['column']}: {a['rule']}")
