"""Context for the ch04+ levels: the catalog the agent reads, the packer
that fits it in a budget, and search_catalog over Postgres full-text.

    python -m scoreboard.context index     # load the dbt catalog into Postgres
    python -m scoreboard.context show      # print the ch04 context and sizes

Everything comes from Trino's information_schema and dbt's manifest.json,
so a new description or test reaches the agent on the next `dbt parse`.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass

from . import config as C


@dataclass
class Item:
    text: str
    priority: int      # 0 = always include
    source: str        # where it came from, kept for provenance


def tokens(text: str) -> int:
    return len(text) // 4          # close enough for budgeting


def pack(items: list[Item], budget: int) -> tuple[str, list[str]]:
    kept, used = [], 0
    for item in sorted(items, key=lambda i: i.priority):
        cost = tokens(item.text)
        if item.priority > 0 and used + cost > budget:
            continue
        kept.append(item)
        used += cost
    body = "\n\n".join(i.text for i in kept)
    return body, [i.source for i in kept]


def _manifest() -> dict:
    return json.loads((C.DBT_DIR / "target" / "manifest.json").read_text())


def level_items(m: dict) -> list[Item]:
    """Objects a later chapter added that this level shows (visibility):
    a model with its described columns, or one described column."""
    from . import visibility as V
    items = []
    for uid, lv in V.tagged(m).items():
        if lv not in V.SHOW:
            continue
        n = m["nodes"].get(uid) or m["sources"].get(uid)
        if n is not None:
            if n["resource_type"] == "source":
                continue  # a model reads it; the model is what to query
            lines = [f"- {n['schema']}.{n['name']}: "
                     f"{_flat(n.get('description'))}"]
            for c, v in (n.get("columns") or {}).items():
                if v.get("description"):
                    lines.append(f"    {c} -- {_flat(v['description'])}")
            items.append(Item("\n".join(lines), 0, uid))
            continue
        base, col = uid.rsplit(".", 1)
        n = m["nodes"].get(base)
        if n is None or _level(n):
            continue  # the column is listed with its tagged model
        c = n["columns"][col]
        items.append(Item(f"- {n['schema']}.{n['name']}.{col}: "
                          f"{_flat(c.get('description'))}", 0, uid))
    return items


def _level(n: dict) -> str | None:
    from .visibility import _level as lv
    return lv(n)


def _flat(text: str | None) -> str:
    return " ".join((text or "").split())


def _tests_by_node(m: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for t in m["nodes"].values():
        if t["resource_type"] != "test":
            continue
        meta = t.get("test_metadata") or {}
        kw = meta.get("kwargs") or {}
        args = kw.get("arguments") or kw
        what = meta.get("name") or t["name"]
        if kw.get("column_name"):
            what += f" on {kw['column_name']}"
        if args.get("values"):
            what += ": " + ", ".join(map(str, args["values"]))
        for dep in t["depends_on"]["nodes"]:
            out.setdefault(dep, []).append(what)
    return out


def catalog_items(budget_padding: int = 0) -> list[Item]:
    """The ch04 context: every raw table with its columns, types,
    descriptions and tests, plus the definitions doc block."""
    from .tools import sql_rows
    m = _manifest()
    _, rows = sql_rows(
        "SELECT table_name, column_name, data_type "
        f"FROM {C.TRINO_CATALOG}.information_schema.columns "
        "WHERE table_schema = 'raw' ORDER BY table_name, ordinal_position")
    schema: dict[str, list[tuple[str, str]]] = {}
    for table, col, typ in rows:
        schema.setdefault(table, []).append((col, typ))
    tests = _tests_by_node(m)
    items = []
    for table, cols in schema.items():
        uid = f"source.opspulse.raw.{table}"
        src = m["sources"].get(uid, {})
        docs = {c: _flat(v.get("description"))
                for c, v in (src.get("columns") or {}).items()}
        lines = [f"- raw.{table}: {_flat(src.get('description'))}".rstrip()]
        for col, typ in cols:
            note = f" -- {docs[col]}" if docs.get(col) else ""
            lines.append(f"    {col} {typ}{note}")
        for t in tests.get(uid, []):
            lines.append(f"    test: {t}")
        items.append(Item("\n".join(lines), 0, uid))
    items += level_items(m)
    defs = m["docs"].get("doc.opspulse.active_customer")
    if defs:
        items.append(Item("Definitions: " + _flat(defs["block_contents"]),
                          0, defs["unique_id"]))
    if budget_padding:
        items.append(Item(padding(budget_padding), 0, "padding"))
    return items


def catalog_context(padding_tokens: int = 0,
                    tables: list[str] | None = None) -> str:
    items = catalog_items(padding_tokens)
    if tables:
        want = tuple(tables)
        items = [i for i in items
                 if any(t in i.source or t in i.text for t in want)]
    body, _ = pack(items, budget=8000)
    return body


def catalog_row(model_name: str, column: str) -> str:
    """Catalog text for one column, from the dbt manifest."""
    m = _manifest()
    tests = _tests_by_node(m)
    for uid, n in list(m["sources"].items()) + list(m["nodes"].items()):
        if n.get("name") != model_name:
            continue
        col = (n.get("columns") or {}).get(column) or {}
        lines = [f"{model_name}.{column}"]
        if col.get("description"):
            lines.append(_flat(col["description"]))
        else:
            lines.append("(no column description)")
        for t in tests.get(uid, []):
            if column in t:
                lines.append(f"test: {t}")
        parent = _flat(n.get("description"))
        if parent:
            lines.append(f"model: {parent}")
        return "\n".join(lines)
    return f"{model_name}.{column}: (not in the dbt catalog)"


# ---------------------------------------------------------------------------
# Context rot (Chapter 4): irrelevant but plausible catalog text
# ---------------------------------------------------------------------------

_AREAS = ["hr", "payroll", "facilities", "marketing", "procurement",
          "legal", "travel", "fleet", "it_assets", "training"]
_NOUNS = ["employee", "badge", "invoice_line", "campaign", "supplier",
          "lease", "expense", "vehicle", "laptop", "course", "room",
          "approval", "budget", "vendor", "shift", "permit"]
_COLS = [("id", "bigint"), ("name", "varchar"), ("created_on", "date"),
         ("updated_on", "date"), ("owner", "varchar"),
         ("amount", "double"), ("status", "varchar"),
         ("cost_center", "varchar"), ("quantity", "bigint"),
         ("region_code", "varchar"), ("notes", "varchar")]


def padding(n_tokens: int, seed: int = 7) -> str:
    """Deterministic archived-table descriptions, about n_tokens long.
    None of them is queryable or relevant to any scoreboard question."""
    rng = random.Random(seed)
    out = ["Archived tables (legacy catalog, read-only archive, not "
           "queryable from this agent; listed for completeness):"]
    i = 0
    while tokens("\n".join(out)) < n_tokens:
        area, noun = rng.choice(_AREAS), rng.choice(_NOUNS)
        i += 1
        cols = rng.sample(_COLS, 5)
        out.append(f"- archive.{area}_{noun}_{i:03d}: {noun.replace('_', ' ')}"
                   f" records kept by the {area.replace('_', ' ')} team "
                   f"until {2015 + i % 8}; superseded and frozen.")
        out += [f"    {c} {t} -- {noun.replace('_', ' ')} {c.replace('_', ' ')}"
                for c, t in cols]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# search_catalog: Postgres full-text over the dbt descriptions
# ---------------------------------------------------------------------------

DDL = """
CREATE SCHEMA IF NOT EXISTS context;
CREATE TABLE IF NOT EXISTS context.catalog (
    unique_id text PRIMARY KEY,
    kind      text NOT NULL,     -- source, model, column, test, doc
    name      text NOT NULL,
    body      text NOT NULL,
    tsv       tsvector GENERATED ALWAYS AS
              (to_tsvector('english', name || ' ' || body)) STORED
);
CREATE INDEX IF NOT EXISTS catalog_tsv ON context.catalog USING gin (tsv);
"""


def pg():
    import psycopg
    return psycopg.connect(C.PG_DSN)


def catalog_rows() -> list[tuple[str, str, str, str]]:
    """Sources, models, columns, tests and doc blocks. Metrics and
    semantic models are left out: list_metrics serves them (Ch5)."""
    m = _manifest()
    rows = []
    for uid, n in list(m["sources"].items()) + list(m["nodes"].items()):
        kind = n["resource_type"]
        if kind not in ("source", "model", "test"):
            continue
        name = (f"raw.{n['name']}" if kind == "source"
                else n["name"])
        body = _flat(n.get("description"))
        if kind == "test":
            body = f"Data test on {', '.join(n['depends_on']['nodes'])}"
        rows.append((uid, kind, name, body))
        for col, c in (n.get("columns") or {}).items():
            if c.get("description"):
                rows.append((f"{uid}.{col}", "column", f"{name}.{col}",
                             _flat(c["description"])))
    for uid, d in m["docs"].items():
        if d["package_name"] == "opspulse":
            rows.append((uid, "doc", d["name"], _flat(d["block_contents"])))
    return rows


def index() -> int:
    rows = catalog_rows()
    with pg() as conn:
        conn.execute(DDL)
        conn.execute("TRUNCATE context.catalog")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO context.catalog (unique_id, kind, name, body) "
                "VALUES (%s, %s, %s, %s)", rows)
    return len(rows)


def tool_search_catalog(query: str, limit: int = 5) -> str:
    sql = """
        SELECT kind, name, body,
               ts_rank(tsv, websearch_to_tsquery('english', %(q)s)) AS rank,
               unique_id
        FROM context.catalog
        WHERE tsv @@ websearch_to_tsquery('english', %(q)s)
        ORDER BY rank DESC, name
        LIMIT %(n)s
    """
    try:
        with pg() as conn:
            hits = conn.execute(sql, {"q": query,
                                      "n": min(int(limit), 10) + 20}
                                ).fetchall()
    except Exception as e:  # the agent sees the error and retries
        return f"ERROR: {str(e)[:300]}"
    from .visibility import hidden
    gone = hidden(_manifest())
    hits = [h for h in hits if h[4] not in gone
            and h[4].rsplit(".", 1)[0] not in gone][:min(int(limit), 10)]
    if not hits:
        return "(no matches; try fewer or different words)"
    return "\n".join(f"[{k}] {n}: {b}" for k, n, b, _, _ in hits)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["index", "show", "search"])
    ap.add_argument("--padding", type=int, default=0)
    ap.add_argument("query", nargs="?")
    a = ap.parse_args()
    if a.action == "index":
        print(f"indexed {index()} catalog rows into context.catalog")
    elif a.action == "search":
        print(tool_search_catalog(a.query or ""))
    else:
        items = catalog_items(a.padding)
        print(catalog_context(a.padding))
        print("\n# sizes (tokens ~ chars/4):")
        for i in items:
            print(f"#   {tokens(i.text):6d}  {i.source}")


if __name__ == "__main__":
    main()
