"""ch09_coding_agents/sqlcheck.py: the Chapter 7 guard's rules for a
compiled model. A model may read the project's sources and models
(from target/manifest.json) instead of the raw tables only."""
import json
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from ch07_mcp.errors import TypedError
from ch07_mcp.guard import BLOCKED

MANIFEST = Path("opspulse_dbt/target/manifest.json")


def allowed_relations() -> set[tuple[str, str, str]]:
    """(catalog, schema, table) of every source and model, lower case."""
    m = json.loads(MANIFEST.read_text())
    nodes = list(m["sources"].values()) + [
        n for n in m["nodes"].values() if n["resource_type"] == "model"]
    return {(n["database"].lower(), n["schema"].lower(),
             (n.get("alias") or n["name"]).lower()) for n in nodes}


def check_model_sql(sql: str) -> None:
    """Raise TypedError unless sql is one read-only query on project
    relations that names no blocked column."""
    try:
        trees = [t for t in sqlglot.parse(sql, read="trino") if t]
    except ParseError as e:
        raise TypedError("SQL_INVALID", str(e).splitlines()[0]) from e
    if len(trees) != 1:
        raise TypedError("MULTI_STATEMENT", f"{len(trees)} statements")
    tree = trees[0]
    if not isinstance(tree, exp.Query) or tree.find(exp.DML, exp.DDL):
        raise TypedError("READ_ONLY", f"{tree.key.upper()} statement")
    allowed = allowed_relations()
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        if t.name in ctes and not t.db:
            continue
        key = (t.catalog.lower(), t.db.lower(), t.name.lower())
        if key not in allowed:
            raise TypedError("TABLE_NOT_ALLOWED", t.sql("trino"))
    blocked = {col for _, col in BLOCKED}
    for col in tree.find_all(exp.Column):
        if col.name.lower() in blocked:
            raise TypedError("PII_COLUMN", col.sql("trino"))
