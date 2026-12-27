"""ch07_mcp/guard.py: check one SQL statement before Trino sees it."""
import json
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from ch07_mcp.errors import TypedError

CATALOG, SCHEMA = "opspulse", "raw"
BLOCKED = {("erp_customers", "contact_email")}  # personal data
# ch13_gov/generate_blocked.py writes this from governance.policies
GENERATED = Path(__file__).with_name("blocked.json")
if GENERATED.exists():
    BLOCKED |= {tuple(p) for p in json.loads(GENERATED.read_text())}


def check_sql(sql: str, tables: dict[str, dict[str, str]]) -> None:
    """Raise TypedError unless sql is one read-only query on allowed
    tables that touches no blocked column. tables maps each raw table
    to {column: type}, read from information_schema at start-up."""
    try:
        trees = [t for t in sqlglot.parse(sql, read="trino") if t]
    except ParseError as e:
        raise TypedError("SQL_INVALID", str(e).splitlines()[0]) from e
    if len(trees) != 1:
        raise TypedError("MULTI_STATEMENT", f"{len(trees)} statements")
    tree = trees[0]
    if not isinstance(tree, exp.Query) or tree.find(exp.DML, exp.DDL):
        raise TypedError("READ_ONLY", f"{tree.key.upper()} statement")
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        if t.name in ctes and not t.db:
            continue
        if (t.catalog or CATALOG, t.db or SCHEMA) != (CATALOG, SCHEMA) \
                or t.name.lower() not in tables:
            raise TypedError("TABLE_NOT_ALLOWED", t.sql("trino"))
    try:
        tree = qualify(tree, schema={SCHEMA: tables}, db=SCHEMA,
                       catalog=CATALOG, dialect="trino")
    except OptimizeError as e:
        raise TypedError("SQL_INVALID", str(e)) from e
    for scope in traverse_scope(tree):
        for col in scope.columns:
            src = scope.sources.get(col.table)
            if isinstance(src, exp.Table) and \
                    (src.name, col.name) in BLOCKED:
                raise TypedError("PII_COLUMN",
                                 f"{SCHEMA}.{src.name}.{col.name}")
