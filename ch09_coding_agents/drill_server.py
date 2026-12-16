"""ch09_coding_agents/drill_server.py: the Chapter 7 server, on a drill.

For a drilled task the harness runs this instead of ch07_mcp.server.
The agent still asks for raw.<table>, as it would in production; after
the guard has passed the query, every raw table is read from the drill
namespace in OPSPULSE_RAW_SCHEMA. No Chapter 7 file changes.

    OPSPULSE_RAW_SCHEMA=raw_drill python -m ch09_coding_agents.drill_server
"""
import os

import sqlglot
from sqlglot import exp

from ch07_mcp import data
from ch07_mcp.guard import CATALOG, SCHEMA

DRILL = os.environ["OPSPULSE_RAW_SCHEMA"]
PORT = int(os.environ.get("OPSPULSE_MCP_PORT", "8765"))  # Listing 9-1


def to_drill(query: str) -> str:
    """Point every opspulse.raw table in query at the drill namespace."""
    tree = sqlglot.parse_one(query, read="trino")
    for t in tree.find_all(exp.Table):
        if t.db == SCHEMA and t.catalog in ("", CATALOG):
            t.set("db", exp.to_identifier(DRILL))
    return tree.sql("trino")


_sql = data._sql


def drill_sql(query: str, user: str):
    return _sql(to_drill(query), user)


data._sql = drill_sql  # run_sql and count_tickets call it at run time

if __name__ == "__main__":
    from ch07_mcp.audit import ensure_schema
    from ch07_mcp.server import mcp

    ensure_schema()
    mcp.run(transport="streamable-http", host="127.0.0.1", port=PORT)
