"""Louvain communities (seeded) and placeholders for summaries."""
from __future__ import annotations

import networkx as nx

from scoreboard.context import pg


def communities(edges: list[tuple[str, str]]) -> list[set[str]]:
    g = nx.Graph()
    g.add_edges_from(edges)
    return nx.community.louvain_communities(g, seed=42)


def load_edges(exclude: tuple[str, ...] = ()) -> list[tuple[str, str]]:
    with pg() as conn:
        rows = conn.execute(
            "SELECT src, dst FROM graph.edges "
            "WHERE source <> 'llm' AND NOT (relation = ANY(%s))",
            (list(exclude),)).fetchall()
    return [(a, b) for a, b in rows]


def index_communities() -> int:
    groups = communities(load_edges(exclude=("HAS_COLUMN",)))
    groups = sorted(groups, key=lambda s: sorted(s))
    with pg() as conn:
        for i, members in enumerate(groups):
            nid = f"community.{i}"
            conn.execute(
                "INSERT INTO graph.nodes (id, kind, name, description) "
                "VALUES (%s, 'community', %s, %s) "
                "ON CONFLICT (id) DO UPDATE SET description = EXCLUDED."
                "description",
                (nid, str(i), f"{len(members)} nodes"))
        conn.commit()
    return len(groups)


if __name__ == "__main__":
    n = index_communities()
    print(f"{n} communities (seed=42)")
