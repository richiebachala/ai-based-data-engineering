"""ch06_graph/embed.py: Ollama embeddings into pgvector columns."""
from __future__ import annotations

import numpy as np
from openai import OpenAI
from pgvector.psycopg import register_vector

from scoreboard.context import pg

EMBED = "qwen3-embedding:0.6b"
TASK = ("Given a question about a data platform, retrieve the catalog "
        "entries that answer it")
# 60s: first call may load qwen3-embedding beside Gemma; do not hang
# the 600s episode budget on an unbounded swap.
client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama",
                timeout=60.0)


def embed(texts: list[str], query: bool = False) -> list[np.ndarray]:
    if query:
        texts = [f"Instruct: {TASK}\nQuery:{t}" for t in texts]
    out = client.embeddings.create(model=EMBED, input=texts)
    return [np.array(d.embedding, dtype=np.float32) for d in out.data]


def fill(table: str, key: str, text_sql: str) -> int:
    with pg() as conn:
        register_vector(conn)
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS "
                     "embedding vector(1024)")
        rows = conn.execute(f"SELECT {key}, {text_sql} FROM {table}"
                            ).fetchall()
        for i in range(0, len(rows), 32):
            batch = rows[i:i + 32]
            for (k, _), v in zip(batch, embed([t for _, t in batch])):
                conn.execute(f"UPDATE {table} SET embedding = %s "
                             f"WHERE {key} = %s", (v, k))
        conn.commit()
    return len(rows)


def main() -> None:
    n_cat = fill("context.catalog", "unique_id",
                 "name || ' ' || body")
    n_g = fill("graph.nodes", "id",
               "name || ' ' || description")
    print(f"embedded {n_cat} catalog rows, {n_g} graph nodes")


if __name__ == "__main__":
    main()
