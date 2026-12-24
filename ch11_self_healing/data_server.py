"""ch11_self_healing/data_server.py: the drill server, plus raw_landing.

Chapter 9's drill server reads every raw table from the drill
namespace. An incident also needs the landing area, where late rows
arrive, so this server lets a query name raw_landing.<table> as well.
The guard still checks every query as if it read opspulse.raw.

    OPSPULSE_RAW_SCHEMA=raw_drill python -m ch11_self_healing.data_server
"""
import sqlglot
from sqlglot import exp

from ch07_mcp import data
from ch07_mcp.guard import CATALOG, SCHEMA
from ch09_coding_agents import drill_server  # patches data._sql

LANDING = "raw_landing"
_run_sql = data.run_sql


def run_sql(query: str, user: str) -> str:
    """Guard the query with raw_landing read as raw, then run it with
    raw pointed at the drill and raw_landing left where it is."""
    try:
        tree = sqlglot.parse_one(query.strip().rstrip(";"), read="trino")
    except sqlglot.ParseError:
        return _run_sql(query, user)       # the guard names the error
    landing = [t for t in tree.find_all(exp.Table)
               if t.db == LANDING and t.catalog in ("", CATALOG)]
    if not landing:
        return _run_sql(query, user)
    guarded = tree.copy()
    for t in guarded.find_all(exp.Table):
        if t.db == LANDING:
            t.set("db", exp.to_identifier(SCHEMA))
    data.check_sql(guarded.sql("trino"), data.raw_tables())
    for t in tree.find_all(exp.Table):
        if t.db == SCHEMA and t.catalog in ("", CATALOG):
            t.set("db", exp.to_identifier(drill_server.DRILL))
    drilled, data._sql = data._sql, drill_server._sql  # no second remap
    try:
        cols, rows = data._sql_retry(tree.sql("trino"), user)
    except data.TypedError:
        raise
    except Exception as e:
        raise data.engine_error(str(e)) from e
    finally:
        data._sql = drilled
    return data._csv(cols, rows)


data.run_sql = run_sql

if __name__ == "__main__":
    from ch07_mcp.audit import ensure_schema
    from ch07_mcp.server import mcp

    ensure_schema()
    mcp.run(transport="streamable-http", host="127.0.0.1",
            port=drill_server.PORT)
