"""scaffold.py SOURCE_TABLE: write stg_<table>.sql and a YAML stub for
one raw source table, every column named. Run from the repo root."""
import sys
from pathlib import Path

import trino

table = sys.argv[1].removeprefix("raw.")
conn = trino.dbapi.connect(host="localhost", port=8080, user="goose",
                           catalog="opspulse", schema="information_schema")
cur = conn.cursor()
cur.execute("select column_name from columns where table_schema = 'raw' "
            "and table_name = ? order by ordinal_position", [table])
cols = [r[0] for r in cur.fetchall()]
if not cols:
    sys.exit(f"no source table raw.{table}")
out = Path("opspulse_dbt/models/staging")
sql = out / f"stg_{table}.sql"
yml = out / f"_stg_{table}.yml"
for f in (sql, yml):
    if f.exists():
        sys.exit(f"{f} exists; edit it instead")
sql.write_text("select " + ",\n       ".join(cols)
               + f"\nfrom {{{{ source('raw', '{table}') }}}}\n")
yml.write_text(f"models:\n  - name: stg_{table}\n    description: TODO\n"
               "    columns:\n" + "".join(
                   f"      - name: {c}\n        description: TODO\n"
                   for c in cols))
print(f"wrote {sql} and {yml}")
