"""ch06_graph/communities.py: Louvain communities and their summaries."""
from __future__ import annotations

import networkx as nx
from pgvector.psycopg import register_vector
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider

from ch06_graph.embed import embed
from scoreboard.context import pg

summary_agent = Agent(OpenAIChatModel(
    "gemma4:12b",
    provider=OllamaProvider(base_url="http://localhost:11434/v1")))


def communities(edges: list[tuple[str, str]]) -> list[set[str]]:
    g = nx.Graph()
    g.add_edges_from(edges)
    # seed: without it the communities, and every summary, change per run
    return nx.community.louvain_communities(g, seed=42)


def load_edges(exclude: tuple[str, ...] = ()) -> list[tuple[str, str]]:
    with pg() as conn:
        rows = conn.execute(
            "SELECT src, dst FROM graph.edges "
            "WHERE source <> 'llm' AND NOT (relation = ANY(%s))",
            (list(exclude),)).fetchall()
    return [(a, b) for a, b in rows]


def describe(members: set[str]) -> str:
    """The members' descriptions, then the edges between them."""
    ids = sorted(members)
    with pg() as conn:
        nodes = conn.execute(
            "SELECT id, coalesce(description, '') FROM graph.nodes "
            "WHERE id = ANY(%s) ORDER BY id", (ids,)).fetchall()
        edges = conn.execute(
            "SELECT src, relation, dst FROM graph.edges "
            "WHERE src = ANY(%s) AND dst = ANY(%s) AND source <> 'llm' "
            "AND relation <> 'HAS_COLUMN' ORDER BY 1, 2, 3",
            (ids, ids)).fetchall()
    lines = [f"{i}: {' '.join(d.split())[:300]}" for i, d in nodes]
    lines += [f"{s} -{r}-> {d}" for s, r, d in edges]
    return "\n".join(lines)


def summarise(i: int, members: set[str]) -> tuple[str, str]:
    facts = describe(members)          # node descriptions + edges inside
    text = summary_agent.run_sync(
        "Summarise what this part of the OpsPulse platform holds, how "
        "its parts connect and what can go wrong, in at most 120 words."
        f"\n\n{facts}").output
    return f"community.{i}", text


def save_summaries(rows: list[tuple[str, str]], vectors) -> None:
    with pg() as conn:
        register_vector(conn)
        conn.execute("ALTER TABLE graph.nodes ADD COLUMN IF NOT EXISTS "
                     "embedding vector(1024)")
        conn.execute("DELETE FROM graph.nodes WHERE kind = 'community'")
        for (nid, text), v in zip(rows, vectors):
            conn.execute(
                "INSERT INTO graph.nodes (id, kind, name, description, "
                "embedding) VALUES (%s, 'community', %s, %s, %s)",
                (nid, nid.split(".")[1], text, v))
        conn.commit()


def index_communities() -> int:
    groups = communities(load_edges(exclude=("HAS_COLUMN",)))
    rows = [summarise(i, members) for i, members in
            enumerate(sorted(groups, key=lambda s: sorted(s)))]
    save_summaries(rows, embed([t for _, t in rows]))
    return len(rows)


if __name__ == "__main__":
    import time
    t0 = time.monotonic()
    n = index_communities()
    print(f"{n} communities (seed=42), summarised and embedded in "
          f"{time.monotonic() - t0:.1f} s")
