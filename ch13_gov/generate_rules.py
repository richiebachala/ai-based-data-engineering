"""ch13_gov/generate_rules.py: Postgres policies → Trino file JSON."""
import json
import os

import psycopg

DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://opspulse:opspulse@localhost:5432/opspulse")


def load_policies():
    with psycopg.connect(DSN) as pg:
        rows = pg.execute(
            "SELECT principal, catalog, schema_name, table_name, "
            "privilege, row_filter, col_name, col_mask "
            "FROM governance.policies "
            "ORDER BY principal, schema_name, table_name").fetchall()
    tables = []
    for r in rows:
        user, cat, schema, table, priv, filt, col, mask = r
        rule = {"user": user, "catalog": cat, "schema": schema,
                "table": table, "privileges": [priv]}
        if filt:
            rule["filter"] = filt
        if col:
            entry = {"name": col}
            if mask:
                entry["mask"] = mask
            else:
                entry["allow"] = False
            rule["columns"] = [entry]
        tables.append(rule)
    # Everyone and everything not named above keeps today's access.
    tables.append({"privileges": ["SELECT", "INSERT", "DELETE",
                                  "UPDATE", "OWNERSHIP"]})
    return {"tables": tables}


if __name__ == "__main__":
    print(json.dumps(load_policies(), indent=2))
