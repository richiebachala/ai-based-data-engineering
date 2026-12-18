"""ch06_graph/build.py: fill graph.nodes / graph.edges from the manifest."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import sqlglot
from sqlglot import exp

from scoreboard import config as C
from scoreboard.context import pg
from scoreboard.lineage import Lineage

HERE = Path(__file__).parent
SCHEMA = (HERE / "schema.sql").read_text()
DOCS = C.CODE / "setup" / "generated"
DOCS_MD = C.DBT_DIR / "models" / "docs.md"


def _flat(text: str | None) -> str:
    return " ".join((text or "").split())


JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)


def model_columns(raw_code: str | None) -> list[str]:
    """Output columns of a model's outer SELECT; [] if it cannot say."""
    sql = JINJA.sub("jinja_relation", raw_code or "")
    try:
        tree = sqlglot.parse_one(sql, read="trino")
    except sqlglot.errors.ParseError:
        return []
    if not isinstance(tree, exp.Query):
        return []
    return [c for c in tree.named_selects
            if c and c not in ("*", "jinja_relation")]


def column_edges(m: dict, gid: dict, node) -> list:
    """HAS_COLUMN and USES_COLUMN. Matches Lineage.column_impact seeds."""
    edges, lin = [], Lineage(m)
    word = re.compile
    for uid, n in list(m["sources"].items()) + list(m["nodes"].items()):
        if uid not in gid:
            continue
        kind = n.get("resource_type")
        if kind not in ("source", "model"):
            continue
        parent = gid[uid]
        prefix = f"raw.{n['name']}" if kind == "source" else n["name"]
        cols = dict(n.get("columns") or {})
        if kind == "model":
            for col in model_columns(n.get("raw_code")):
                cols.setdefault(col, {})
        for col, c in cols.items():
            cid = node("column", f"{prefix}.{col}",
                       (c or {}).get("description"))
            edges.append((parent, "HAS_COLUMN", cid, "manifest", {}))

    for uid, n in m["nodes"].items():
        if n.get("resource_type") != "model" or uid not in gid:
            continue
        code = n.get("raw_code") or ""
        for p in m["parent_map"].get(uid, []):
            if p not in gid or not p.startswith("source."):
                continue
            src = m["sources"][p]
            for col in (src.get("columns") or {}):
                if word(rf"\b{col}\b").search(code):
                    cid = f"column.raw.{src['name']}.{col}"
                    edges.append((gid[uid], "USES_COLUMN", cid,
                                  "manifest", {}))

    for uid, sm in m.get("semantic_models", {}).items():
        if uid not in gid:
            continue
        for e in lin._elements(sm):
            col = e.get("expr") or e["name"]
            parents = [p for p in m["parent_map"].get(uid, [])
                       if p in gid]
            for p in parents:
                cid = f"column.{m['nodes'][p]['name']}.{col}"
                node("column", f"{m['nodes'][p]['name']}.{col}")
                edges.append((gid[uid], "USES_COLUMN", cid, "manifest", {}))

    for uid, met in m.get("metrics", {}).items():
        if uid not in gid:
            continue
        for sm_uid, sm in m.get("semantic_models", {}).items():
            for e in lin._elements(sm):
                col = e.get("expr") or e["name"]
                names = {e["name"]}
                if not lin._metric_uses(met, sm, names, col):
                    continue
                for p in m["parent_map"].get(sm_uid, []):
                    if p in m.get("nodes", {}):
                        cid = (f"column.{m['nodes'][p]['name']}.{col}")
                        edges.append((gid[uid], "USES_COLUMN", cid,
                                      "manifest", {}))
    return edges


def test_edges(m: dict, gid: dict, node) -> list:
    edges = []
    for n in m["nodes"].values():
        if n.get("resource_type") != "test":
            continue
        meta = n.get("test_metadata") or {}
        if meta.get("name") != "relationships":
            continue
        kw = meta.get("kwargs") or {}
        args = kw.get("arguments") or kw
        field = args.get("field")
        col = kw.get("column_name")
        deps = n.get("depends_on", {}).get("nodes") or []
        srcs = [d for d in deps if d.startswith("source.")]
        if len(srcs) < 2 or not col or not field:
            continue
        from_uid, to_uid = srcs[0], srcs[1]
        if from_uid not in gid or to_uid not in gid:
            continue
        a = node("column",
                 f"raw.{m['sources'][from_uid]['name']}.{col}")
        b = node("column",
                 f"raw.{m['sources'][to_uid]['name']}.{field}")
        edges.append((a, "REFERENCES", b, "test", {}))
    return edges


def document_nodes(node) -> None:
    for path in sorted((DOCS / "runbooks").glob("*.md")):
        node("document", path.stem, path.read_text()[:400])
    if DOCS_MD.exists():
        node("document", "docs", DOCS_MD.read_text()[:400])


def build(m: dict) -> tuple[dict, list]:
    nodes, edges, gid = {}, [], {}          # gid: dbt unique_id -> node id

    def node(kind, name, desc="", **attrs):
        nid = f"{kind}.{name}"
        if nid not in nodes:
            nodes[nid] = (kind, name, _flat(desc), attrs)
        return nid

    def edge(src, rel, dst, source="manifest", **attrs):
        edges.append((src, rel, dst, source, attrs))

    for uid, s in m["sources"].items():
        gid[uid] = node("source", f"raw.{s['name']}", s.get("description"))
    for uid, n in m["nodes"].items():
        if n["resource_type"] == "model":
            gid[uid] = node("model", n["name"], n.get("description"))
    for key, kind in (("semantic_models", "semantic_model"),
                      ("metrics", "metric"), ("exposures", "exposure")):
        for uid, x in m.get(key, {}).items():
            gid[uid] = node(kind, x["name"], x.get("description"))

    for child, parents in m["parent_map"].items():
        for p in parents:
            if child in gid and p in gid:
                edge(gid[child], "BUILT_FROM", gid[p])
                if child.startswith("exposure."):
                    edge(gid[p], "CONSUMED_BY", gid[child])

    for uid, sm in m.get("semantic_models", {}).items():
        for e in sm.get("entities") or []:
            ent = node("entity", e["name"])
            edge(gid[uid], "JOINS_VIA", ent, role=e["type"],
                 column=e.get("expr") or e["name"])

    for uid, x in list(m.get("metrics", {}).items()) + list(
            m["nodes"].items()):
        owner = (x.get("config") or {}).get("meta", {}).get("owner")
        if owner and uid in gid:
            edge(gid[uid], "OWNED_BY", node("team", owner))
    for uid, x in m.get("exposures", {}).items():
        owner = (x.get("owner") or {}).get("name")
        if owner:
            edge(gid[uid], "OWNED_BY", node("team", owner))

    document_nodes(node)
    edges += column_edges(m, gid, node)     # HAS_COLUMN, USES_COLUMN
    edges += test_edges(m, gid, node)       # REFERENCES, source='test'
    return nodes, edges


def apply_schema(conn) -> None:
    for stmt in SCHEMA.split(";"):
        s = stmt.strip()
        if s:
            conn.execute(s)


def write(nodes: dict, edges: list) -> None:
    with pg() as conn:
        conn.execute("SET client_min_messages TO WARNING")
        apply_schema(conn)
        conn.execute("TRUNCATE graph.edges, graph.nodes CASCADE")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO graph.nodes (id, kind, name, description, "
                "attrs) VALUES (%s, %s, %s, %s, %s::jsonb)",
                [(nid, k, n, d, json.dumps(a))
                 for nid, (k, n, d, a) in nodes.items()])
            seen = set()
            rows = []
            for src, rel, dst, source, attrs in edges:
                key = (src, rel, dst, source)
                if key in seen or src not in nodes or dst not in nodes:
                    continue
                seen.add(key)
                rows.append((src, rel, dst, source, json.dumps(attrs)))
            cur.executemany(
                "INSERT INTO graph.edges (src, relation, dst, source, "
                "attrs) VALUES (%s, %s, %s, %s, %s::jsonb)", rows)
        conn.commit()


def counts(nodes: dict, edges: list) -> str:
    kinds = Counter(k for k, _, _, _ in nodes.values())
    rels = Counter(r for _, r, _, _, _ in edges)
    lines = ["nodes by kind:"]
    for k, n in sorted(kinds.items()):
        lines.append(f"  {k:16s} {n}")
    lines.append("edges by relation:")
    for k, n in sorted(rels.items()):
        lines.append(f"  {k:16s} {n}")
    lines.append(f"total {len(nodes)} nodes, {len(edges)} edges")
    return "\n".join(lines)


def main() -> None:
    m = json.loads((C.DBT_DIR / "target" / "manifest.json").read_text())
    nodes, edges = build(m)
    write(nodes, edges)
    print(counts(nodes, edges))


if __name__ == "__main__":
    main()
