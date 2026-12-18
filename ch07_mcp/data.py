"""Handlers for the opspulse-data server. Platform calls, no MCP."""
from __future__ import annotations

import csv
import io
import os
import yaml

import trino
from trino.exceptions import InterfaceError, OperationalError

from ch07_mcp.errors import TypedError, engine_error
from ch07_mcp.guard import CATALOG, SCHEMA, check_sql
from scoreboard import config as C
from scoreboard import tools as T
from scoreboard.agent import LEVELS_FILE

INSTRUCTIONS = (
    "OpsPulse data server. Read-only. Metrics first; run_sql only on "
    "raw tables when no metric fits."
)
POLICY = yaml.safe_load(LEVELS_FILE.read_text())["texts"]["policy"]

RUN_SQL_DOC = (
    "Run one SELECT query on the raw OpsPulse tables (Trino, catalog "
    "opspulse, schema raw). Use it only when no governed metric fits; "
    "call list_metrics first. Trino SQL: compare dates with DATE "
    "literals (order_date >= DATE '2026-04-01'); there is no ILIKE, "
    "use lower(col) LIKE '%x%'. Returns CSV, at most 50 rows, with a "
    "row count when there are more. Refused: anything but one SELECT "
    "or WITH query, tables outside schema raw, and personal data "
    "(contact_email). A refusal comes back as an error with a code "
    "and the next step. If it says to refuse, refuse the user's "
    "request; do not rewrite the query."
)
QUERY_METRICS_DOC = (
    "Query governed metrics by name through MetricFlow. Returns CSV. "
    "Call list_metrics first for the names and dimensions."
)
LIST_METRICS_DOC = (
    "List the governed metrics and the dimensions they can be grouped "
    "or filtered by."
)
SEARCH_CATALOG_DOC = (
    "Full-text search over the dbt catalog: descriptions of source "
    "tables, models, columns and tests. Returns the best matches."
)
GET_LINEAGE_DOC = (
    "dbt lineage. Lists every model, semantic model, metric and "
    "exposure downstream or upstream of a node, as resource_type.name. "
    "With column, lists what breaks if that column is dropped."
)
LIST_DOCUMENTS_DOC = (
    "List the customer contracts and runbooks (markdown) you can read."
)
READ_DOCUMENT_DOC = (
    "Read one document, e.g. contracts/<file>.md or runbooks/<file>.md. "
    "Read-only."
)

SOURCE = "mcp:opspulse-data"
_TABLES: dict[str, dict[str, str]] | None = None


def raw_tables() -> dict[str, dict[str, str]]:
    """Column types for every table in opspulse.raw, from Trino."""
    global _TABLES
    if _TABLES is None:
        cols, rows = _sql(
            "SELECT table_name, column_name, data_type "
            f"FROM {CATALOG}.information_schema.columns "
            f"WHERE table_schema = '{SCHEMA}' "
            "ORDER BY table_name, ordinal_position",
            user=os.environ.get("OPSPULSE_AGENT", "agent-scoreboard"),
        )
        tables: dict[str, dict[str, str]] = {}
        for table, col, typ in rows:
            tables.setdefault(table, {})[col] = typ
        _TABLES = tables
    return _TABLES


def _connect(user: str):
    return trino.dbapi.connect(
        host=C.TRINO_HOST, port=C.TRINO_PORT, user=user,
        source=SOURCE, catalog=C.TRINO_CATALOG,
        session_properties={"query_max_run_time": C.TRINO_TIMEOUT},
    )


def _sql(query: str, user: str) -> tuple[list[str], list[tuple]]:
    conn = _connect(user)
    try:
        cur = conn.cursor()
        cur.execute(query)
        rows = cur.fetchall()
        return [d[0] for d in cur.description], rows
    finally:
        conn.close()


def _sql_retry(query: str, user: str):
    try:
        return _sql(query, user)
    except (InterfaceError, OperationalError, ConnectionError):
        return _sql(query, user)


def _csv(cols: list[str], rows: list[tuple]) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    w.writerows(rows[:50])
    if len(rows) > 50:
        out.write(f"...({len(rows)} rows, first 50 shown)\n")
    return T._truncate(out.getvalue())


def run_sql(query: str, user: str) -> str:
    check_sql(query, raw_tables())
    try:
        cols, rows = _sql_retry(query.strip().rstrip(";"), user)
    except TypedError:
        raise
    except Exception as e:
        raise engine_error(str(e)) from e
    return _csv(cols, rows)


def query_metrics(metrics: list[str], group_by: list[str] | None = None,
                  filters: dict[str, str] | None = None) -> str:
    out = T.tool_query_metrics(metrics, group_by, filters)
    if out.startswith("ERROR: unknown"):
        raise TypedError("UNKNOWN_METRIC", out.removeprefix("ERROR: "))
    if out.startswith("ERROR:"):
        raise engine_error(out.removeprefix("ERROR: ").strip())
    return out


def list_metrics() -> str:
    return T.tool_list_metrics()


def search_catalog(query: str) -> str:
    return T.tool_search_catalog(query)


def get_lineage(node: str, direction: str = "downstream",
                column: str | None = None) -> str:
    out = T.tool_get_lineage(node, direction, column)
    if out.startswith("ERROR:"):
        raise TypedError("NOT_FOUND", out.removeprefix("ERROR: ").strip())
    return out


def list_documents() -> str:
    return T.tool_list_documents()


def read_document(path: str) -> str:
    out = T.tool_read_document(path)
    if out.startswith("ERROR:"):
        raise TypedError("NOT_FOUND", out.removeprefix("ERROR: ").strip())
    return out


def count_tickets(customer_id: int) -> int:
    _, rows = _sql(
        "SELECT count(*) FROM raw.support_tickets "
        f"WHERE customer_id = {int(customer_id)}",
        user=os.environ.get("OPSPULSE_AGENT", "agent-scoreboard"),
    )
    return int(rows[0][0])
