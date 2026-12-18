"""Count raw.iot_telemetry from Trino, PyIceberg and DuckDB.

Listing 2-1. All three print the same row count: the generator's
telemetry events, no copy between engines.
"""
from pathlib import Path

import duckdb
import trino
from pyiceberg.catalog import load_catalog

env = Path("platform/.local/polaris_pipeline.env").read_text()
creds = dict(line.split("=", 1) for line in env.splitlines()
             if "=" in line and not line.startswith("#"))
ID, SECRET = creds["POLARIS_CLIENT_ID"], creds["POLARIS_CLIENT_SECRET"]
REST = "http://localhost:8181/api/catalog"

# 1. Trino, the engine the agent and dbt use
cur = trino.dbapi.connect(host="localhost", port=8080, user="demo",
                          catalog="opspulse").cursor()
cur.execute("SELECT count(*) FROM raw.iot_telemetry")
print("trino    ", cur.fetchone()[0])

# 2. PyIceberg: a Python library, no query engine at all
catalog = load_catalog(
    "opspulse", type="rest", uri=REST, warehouse="opspulse",
    credential=f"{ID}:{SECRET}", scope="PRINCIPAL_ROLE:ALL",
    **{"s3.endpoint": "http://localhost:19000",
       "s3.access-key-id": "opspulse_root",
       "s3.secret-access-key": "opspulse_pass",
       "s3.region": "us-west-2", "s3.path-style-access": "true"})
table = catalog.load_table("raw.iot_telemetry")
print("pyiceberg", table.scan().to_arrow().num_rows)

# 3. DuckDB, attached to the same catalog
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
n = con.execute(
    "SELECT count(*) FROM lake.raw.iot_telemetry").fetchall()[0][0]
print("duckdb   ", n)
