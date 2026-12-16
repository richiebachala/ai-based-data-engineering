"""ch13_gov/duckdb_bypass.py: the Chapter 2 attach; no Trino."""
from pathlib import Path

import duckdb

env = Path("platform/.local/polaris_pipeline.env").read_text()
creds = dict(line.split("=", 1) for line in env.splitlines()
             if "=" in line and not line.startswith("#"))
ID, SECRET = creds["POLARIS_CLIENT_ID"], creds["POLARIS_CLIENT_SECRET"]
REST = "http://localhost:8181/api/catalog"

con = duckdb.connect()
con.execute("INSTALL iceberg; LOAD iceberg")
con.execute(f"""CREATE SECRET polaris (TYPE iceberg,
    CLIENT_ID '{ID}', CLIENT_SECRET '{SECRET}',
    OAUTH2_SCOPE 'PRINCIPAL_ROLE:ALL',
    OAUTH2_SERVER_URI '{REST}/v1/oauth/tokens')""")
con.execute("""CREATE SECRET rustfs (TYPE s3, KEY_ID 'opspulse_root',
    SECRET 'opspulse_pass', ENDPOINT 'localhost:19000',
    URL_STYLE 'path', USE_SSL false, REGION 'us-west-2')""")
con.execute(f"""ATTACH 'opspulse' AS lake (TYPE iceberg,
    SECRET polaris, ENDPOINT '{REST}')""")
print(con.execute("""
  SELECT customer_id, contact_email
  FROM lake.raw.erp_customers
  LIMIT 3
""").fetchall())
