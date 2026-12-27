"""Local search: vector seed on graph.nodes, then 1–2 hops."""
from __future__ import annotations

from pgvector.psycopg import register_vector

from ch06_graph.embed import embed
from scoreboard.context import pg


def explore_graph(query: str, hops: int = 2) -> str:
    """Neighbourhood of the nodes that match query, with walked edges."""
    try:
        [v] = embed([query], query=True)
        with pg() as conn:
            register_vector(conn)
            seeds = conn.execute(
                "SELECT id FROM graph.nodes "
                "WHERE embedding IS NOT NULL AND kind <> 'community' "
                "ORDER BY embedding <=> %s LIMIT 3", (v,)).fetchall()
            if not seeds:
                seeds = conn.execute(
                    "SELECT id FROM graph.nodes "
                    "WHERE name ILIKE %s AND kind <> 'community' "
                    "LIMIT 3",
                    (f"%{query.split()[-1]}%",)).fetchall()
            ids = [s[0] for s in seeds]
            if not ids:
                return "(no matches)"
            edges = conn.execute(
                """
                WITH RECURSIVE walk (id, depth) AS (
                    SELECT unnest(%s::text[]), 0
                  UNION ALL
                    SELECT CASE WHEN e.src = w.id THEN e.dst ELSE e.src
                           END, w.depth + 1
                    FROM walk w JOIN graph.edges e
                      ON e.src = w.id OR e.dst = w.id
                    WHERE w.depth < %s AND e.source <> 'llm'
                ) CYCLE id SET is_cycle USING path
                SELECT DISTINCT e.src, e.relation, e.dst
                FROM graph.edges e
                WHERE e.src IN (SELECT id FROM walk WHERE NOT is_cycle)
                  AND e.dst IN (SELECT id FROM walk WHERE NOT is_cycle)
                  AND e.source <> 'llm'
                LIMIT 40
                """, (ids, hops)).fetchall()
    except Exception as e:
        return f"ERROR: {str(e)[:300]}"
    lines = ["seeds: " + ", ".join(ids)]
    lines += [f"{s} -{r}-> {d}" for s, r, d in edges]
    return "\n".join(lines) or "(nothing)"
