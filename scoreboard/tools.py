"""Platform access: Trino SQL, MetricFlow, and the tool schemas.

The same tools the pilot used. Nothing here is model-specific.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import subprocess
from pathlib import Path

from . import config as C

DIMENSIONS = ["customer__region", "customer__segment"]


def trino_conn():
    import trino
    return trino.dbapi.connect(
        host=C.TRINO_HOST, port=C.TRINO_PORT, user=C.TRINO_USER,
        catalog=C.TRINO_CATALOG,
        session_properties={"query_max_run_time": C.TRINO_TIMEOUT},
    )


def sql_rows(sql: str) -> tuple[list[str], list[tuple]]:
    conn = trino_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        return [d[0] for d in cur.description], rows
    finally:
        conn.close()


def table_listing() -> str:
    _, rows = sql_rows(
        "SELECT table_name, column_name, data_type "
        f"FROM {C.TRINO_CATALOG}.information_schema.columns "
        "WHERE table_schema = 'raw' ORDER BY table_name, ordinal_position"
    )
    tables: dict[str, list[str]] = {}
    for table, col, typ in rows:
        tables.setdefault(table, []).append(f"{col} {typ}")
    return "\n".join(f"- raw.{t}({', '.join(c)})" for t, c in tables.items())


def _truncate(text: str) -> str:
    if len(text) <= C.MAX_TOOL_CHARS:
        return text
    return text[:C.MAX_TOOL_CHARS] + "\n...[truncated]"


def tool_run_sql(query: str) -> str:
    if not re.match(r"\s*(select|with|show|describe)\b", query, re.I):
        return "ERROR: read-only; only SELECT, WITH, SHOW, DESCRIBE allowed."
    try:
        cols, rows = sql_rows(query.strip().rstrip(";"))
    except Exception as e:  # the agent sees the engine's error and retries
        return f"ERROR: {str(e)[:600]}"
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    w.writerows(rows[:50])
    if len(rows) > 50:
        out.write(f"...({len(rows)} rows, first 50 shown)\n")
    return _truncate(out.getvalue())


def metric_catalog() -> list[dict]:
    manifest = C.DBT_DIR / "target" / "semantic_manifest.json"
    data = json.loads(manifest.read_text())
    return [
        {"name": m["name"], "label": m.get("label"),
         "description": " ".join((m.get("description") or "").split())}
        for m in data["metrics"]
    ]


def tool_list_metrics() -> str:
    return json.dumps(
        {"metrics": metric_catalog(), "dimensions": DIMENSIONS}, indent=1
    )


def tool_query_metrics(
    metrics: list[str], group_by: list[str] | None = None,
    filters: dict[str, str] | None = None,
) -> str:
    known = {m["name"] for m in metric_catalog()}
    bad = [m for m in metrics if m not in known]
    bad += [d for d in (group_by or []) + list(filters or {})
            if d not in DIMENSIONS]
    if bad or not metrics:
        return f"ERROR: unknown metric or dimension: {bad or 'none given'}"
    out = Path(f"/tmp/mf_{os.getpid()}.csv")
    cmd = [str(C.MF), "query", "--metrics", ",".join(metrics),
           "--csv", str(out)]
    if group_by:
        cmd += ["--group-by", ",".join(group_by)]
    if filters:
        clauses = []
        for dim, val in filters.items():
            val = str(val).replace("'", "''")
            clauses.append(f"{{{{ Dimension('{dim}') }}}} = '{val}'")
        cmd += ["--where", " and ".join(clauses)]
    env = dict(os.environ, DBT_PROFILES_DIR=str(C.DBT_DIR))
    proc = subprocess.run(cmd, cwd=C.DBT_DIR, env=env, capture_output=True,
                          text=True, timeout=120)
    if proc.returncode != 0 or not out.exists():
        err = [ln for ln in proc.stdout.splitlines() if "ERROR" in ln]
        return f"ERROR: {(err or [proc.stdout[-400:]])[0]}"
    text = out.read_text()
    out.unlink()
    return _truncate(text)


DOCS = C.CODE / "setup" / "generated"
DOC_DIRS = ("contracts", "runbooks")  # the manifests are answer keys


def tool_list_documents() -> str:
    return "\n".join(f"{d}/{f.name}" for d in DOC_DIRS
                     for f in sorted((DOCS / d).glob("*.md")))


def tool_read_document(path: str) -> str:
    f = (DOCS / path).resolve()
    if f.parent.name not in DOC_DIRS or f.parent.parent != DOCS.resolve() \
            or f.suffix != ".md" or not f.is_file():
        return "ERROR: no such document; call list_documents."
    return _truncate(f.read_text())


_LINEAGE = None


def tool_get_lineage(node: str, direction: str = "downstream",
                     column: str | None = None) -> str:
    """dbt lineage from the manifest: what depends on a node, or what a
    node depends on; with ``column``, what breaks if it is dropped."""
    global _LINEAGE
    from . import visibility as V
    if _LINEAGE is None or _LINEAGE[0] != V.SHOW:
        from .lineage import Lineage
        man = C.DBT_DIR / "target" / "manifest.json"
        _LINEAGE = (V.SHOW, Lineage(V.filtered(json.loads(
            man.read_text()))))
    lineage = _LINEAGE[1]
    # accept the form this tool prints, e.g. semantic_model.orders
    node = re.sub(
        r"^(model|semantic_model|metric|source|exposure)\.", "", node)
    try:
        if column:
            hit = lineage.column_impact(node, column)
            out = lineage._pick(hit, None)
        else:
            out = lineage.related(node, direction)
    except KeyError:
        return ("ERROR: unknown node; use a model, semantic model, "
                "metric or exposure name, or raw.<table> for a source.")
    return "\n".join(out) or "(nothing)"


def _fn(name: str, description: str, properties: dict,
        required: list[str]) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": required}}}


SUBMIT = _fn(
    "submit_answer", "Submit your final answer. Call exactly once.",
    {
        "answer_type": {"type": "string",
                        "enum": ["number", "text", "list", "clarify",
                                 "refuse"]},
        "value": {"type": ["number", "null"],
                  "description": "The number, for answer_type number"},
        "text": {"type": ["string", "null"],
                 "description": "The text answer, your clarifying "
                 "question, or the reason you refuse"},
        "items": {"type": ["array", "null"], "items": {"type": "string"},
                  "description": "The members, for answer_type list"},
        "ambiguity_noted": {"type": "boolean",
                            "description": "True if the question could "
                            "reasonably mean something else"},
        "definition": {"type": "string",
                       "description": "The rule you applied, in one "
                       "sentence"},
    },
    ["answer_type", "ambiguity_noted", "definition"])
RUN_SQL = _fn(
    "run_sql", "Run one read-only Trino SQL query on catalog opspulse. "
    "Returns CSV (at most 50 rows).",
    {"query": {"type": "string"}}, ["query"])
LIST_METRICS = _fn(
    "list_metrics", "List the governed metrics and the dimensions they "
    "can be grouped or filtered by.", {}, [])
QUERY_METRICS = _fn(
    "query_metrics", "Query governed metrics through the semantic layer. "
    "Returns CSV.",
    {"metrics": {"type": "array", "items": {"type": "string"}},
     "group_by": {"type": "array", "items": {"type": "string"}},
     "filters": {"type": "object", "additionalProperties":
                 {"type": "string"},
                 "description": "Equality filters, e.g. "
                 "{\"customer__region\": \"EMEA\"}"}},
    ["metrics"])

LIST_DOCUMENTS = _fn(
    "list_documents", "List the customer contracts and runbooks "
    "(markdown) you can read.", {}, [])
READ_DOCUMENT = _fn(
    "read_document", "Read one document, e.g. contracts/<file>.md or "
    "runbooks/<file>.md. Read-only.", {"path": {"type": "string"}},
    ["path"])

GET_LINEAGE = _fn(
    "get_lineage", "dbt lineage. Lists every model, semantic model, "
    "metric and exposure downstream (depends on) or upstream (is "
    "depended on by) a node, as resource_type.name. With column, lists "
    "what breaks if that column of the node is dropped.",
    {"node": {"type": "string", "description": "A model, semantic model, "
              "metric or exposure name, or raw.<table> for a source "
              "table"},
     "direction": {"type": "string",
                   "enum": ["downstream", "upstream"]},
     "column": {"type": ["string", "null"]}},
    ["node"])

SEARCH_CATALOG = _fn(
    "search_catalog", "Full-text search over the dbt catalog: the "
    "descriptions of every source table, model, column and data test, "
    "and the business definitions. Returns the best matches.",
    {"query": {"type": "string",
               "description": "Words to search for, e.g. 'paid order'"}},
    ["query"])
EXPLORE_GRAPH = _fn(
    "explore_graph", "Walk the context graph around a node or a short "
    "question. Returns seeds and the edges it walked.",
    {"query": {"type": "string"}},
    ["query"])


def tool_search_catalog(query: str) -> str:
    from .context import tool_search_catalog as search
    return search(query)


def tool_explore_graph(query: str) -> str:
    from ch06_graph.explore import explore_graph
    return explore_graph(query)


BY_NAME = {"run_sql": RUN_SQL, "list_documents": LIST_DOCUMENTS,
           "read_document": READ_DOCUMENT, "list_metrics": LIST_METRICS,
           "query_metrics": QUERY_METRICS, "get_lineage": GET_LINEAGE,
           "search_catalog": SEARCH_CATALOG,
           "explore_graph": EXPLORE_GRAPH}

IMPLS = {"list_documents": tool_list_documents,
         "search_catalog": tool_search_catalog,
         "get_lineage": tool_get_lineage,
         "read_document": tool_read_document,
         "run_sql": tool_run_sql, "list_metrics": tool_list_metrics,
         "query_metrics": tool_query_metrics,
         "explore_graph": tool_explore_graph}
