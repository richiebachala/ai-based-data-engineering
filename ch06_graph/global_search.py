"""ch06_graph/global_search.py: map over community summaries, reduce."""
from __future__ import annotations

from pgvector.psycopg import register_vector
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider

from ch06_graph.embed import embed
from scoreboard.context import pg

_model = OpenAIChatModel(
    "gemma4:12b",
    provider=OllamaProvider(base_url="http://localhost:11434/v1"))
map_agent = Agent(_model)
reduce_agent = Agent(_model)


def global_search(question: str, top: int = 4) -> str:
    [v] = embed([question], query=True)
    with pg() as conn:
        register_vector(conn)
        summaries = conn.execute(
            "SELECT id, description FROM graph.nodes "
            "WHERE kind = 'community' ORDER BY embedding <=> %s "
            "LIMIT %s", (v, top)).fetchall()
    partials = [map_agent.run_sync(
        f"Community {cid}:\n{text}\n\nQuestion: {question}\n"
        "Answer from this community only, or reply NONE.").output
        for cid, text in summaries]
    useful = [p for p in partials if p.strip() != "NONE"]
    return reduce_agent.run_sync(
        f"Question: {question}\n\nPartial answers:\n"
        + "\n---\n".join(useful)
        + "\n\nCombine them into one answer. Keep every fact; "
          "drop repeats.").output


if __name__ == "__main__":
    import sys
    import time
    t0 = time.monotonic()
    print(global_search(" ".join(sys.argv[1:])))
    print(f"({time.monotonic() - t0:.1f} s)")
