"""Impact walks: Listing 6-4 for columns, graph.impact for a node."""
from __future__ import annotations

from pathlib import Path

import networkx as nx

from scoreboard.context import pg

COLUMN_SQL = (Path(__file__).parent / "impact.sql").read_text()
DOWN_SQL = """
WITH RECURSIVE walk (id, depth) AS (
    SELECT i.down, 1
    FROM graph.impact i
    WHERE i.up = %(node)s
  UNION ALL
    SELECT i.down, w.depth + 1
    FROM walk w JOIN graph.impact i ON i.up = w.id
    WHERE w.depth < 8
) CYCLE id SET is_cycle USING path
SELECT DISTINCT n.kind || '.' || n.name AS hit
FROM walk w JOIN graph.nodes n ON n.id = w.id
WHERE NOT w.is_cycle
ORDER BY hit;
"""
UP_SQL = """
WITH RECURSIVE walk (id, depth) AS (
    SELECT i.up, 1
    FROM graph.impact i
    WHERE i.down = %(node)s
  UNION ALL
    SELECT i.up, w.depth + 1
    FROM walk w JOIN graph.impact i ON i.down = w.id
    WHERE w.depth < 8
) CYCLE id SET is_cycle USING path
SELECT DISTINCT n.kind || '.' || n.name AS hit
FROM walk w JOIN graph.nodes n ON n.id = w.id
WHERE NOT w.is_cycle
ORDER BY hit;
"""


def column_hits(column_id: str) -> list[str]:
    with pg() as conn:
        rows = conn.execute(COLUMN_SQL, {"column": column_id}).fetchall()
    return [r[0] for r in rows]


def downstream(node_id: str) -> list[str]:
    with pg() as conn:
        rows = conn.execute(DOWN_SQL, {"node": node_id}).fetchall()
    return [r[0] for r in rows]


def upstream(node_id: str) -> list[str]:
    with pg() as conn:
        rows = conn.execute(UP_SQL, {"node": node_id}).fetchall()
    return [r[0] for r in rows]


def impact_graph() -> nx.DiGraph:
    g = nx.DiGraph()
    with pg() as conn:
        for up, down, _ in conn.execute(
                "SELECT up, down, relation FROM graph.impact"):
            g.add_edge(up, down)
    return g


def nx_downstream(node_id: str) -> list[str]:
    g = impact_graph()
    if node_id not in g:
        return []
    hits = nx.descendants(g, node_id)
    labels = []
    with pg() as conn:
        for nid in hits:
            row = conn.execute(
                "SELECT kind || '.' || name FROM graph.nodes "
                "WHERE id = %s", (nid,)).fetchone()
            if row:
                labels.append(row[0])
    return sorted(labels)
