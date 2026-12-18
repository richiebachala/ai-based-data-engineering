"""Hybrid search_catalog: full-text + vector, fused with RRF."""
from __future__ import annotations

from pgvector.psycopg import register_vector

from ch06_graph.embed import embed
from scoreboard.context import pg

HYBRID = """
WITH q AS (SELECT websearch_to_tsquery('english', %(q)s) AS tsq),
fts AS (
    SELECT unique_id, row_number() OVER (
               ORDER BY ts_rank(tsv, q.tsq) DESC) AS r
    FROM context.catalog, q WHERE tsv @@ q.tsq
    ORDER BY r LIMIT 20),
vec AS (
    SELECT unique_id, row_number() OVER (
               ORDER BY embedding <=> %(v)s) AS r
    FROM context.catalog
    WHERE embedding IS NOT NULL
    ORDER BY r LIMIT 20)
SELECT c.kind, c.name, c.body,
       coalesce(1.0 / (60 + fts.r), 0)
     + coalesce(1.0 / (60 + vec.r), 0) AS score
FROM fts FULL JOIN vec USING (unique_id)
JOIN context.catalog c USING (unique_id)
ORDER BY score DESC, c.name
LIMIT %(n)s
"""
FTS = """
SELECT unique_id, name
FROM context.catalog
WHERE tsv @@ websearch_to_tsquery('english', %(q)s)
ORDER BY ts_rank(tsv, websearch_to_tsquery('english', %(q)s)) DESC, name
LIMIT %(n)s
"""
VEC = """
SELECT unique_id, name
FROM context.catalog
WHERE embedding IS NOT NULL
ORDER BY embedding <=> %(v)s
LIMIT %(n)s
"""


def tool_search_catalog(query: str, limit: int = 5) -> str:
    try:
        [v] = embed([query], query=True)
        with pg() as conn:
            register_vector(conn)
            hits = conn.execute(HYBRID, {"q": query, "v": v,
                                         "n": min(int(limit), 10)}
                                ).fetchall()
    except Exception as e:
        return f"ERROR: {str(e)[:300]}"
    if not hits:
        return "(no matches; try fewer or different words)"
    return "\n".join(f"[{k}] {n}: {b}" for k, n, b, _ in hits)


def search_names(query: str, mode: str, limit: int = 10) -> list[str]:
    n = min(int(limit), 20)
    with pg() as conn:
        register_vector(conn)
        if mode == "fts":
            rows = conn.execute(FTS, {"q": query, "n": n}).fetchall()
            return [r[1] for r in rows]
        [v] = embed([query], query=True)
        if mode == "vector":
            rows = conn.execute(VEC, {"v": v, "n": n}).fetchall()
            return [r[1] for r in rows]
        rows = conn.execute(HYBRID, {"q": query, "v": v, "n": n}).fetchall()
        return [r[1] for r in rows]
