# Chapter 6: Context Graphs and GraphRAG
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far (Trino over Iceberg in Polaris, the dbt
project with its MetricFlow semantic models, Postgres, Gemma 4 12B on
Ollama). The Postgres image is already `pgvector/pgvector:1.0.0-pg18`, so
Listing 6-1 only runs `CREATE EXTENSION`. The embedding model runs in the
same Ollama as the agent:

```bash
ollama pull qwen3-embedding:0.6b
```

`networkx` and `pgvector` (the Python client, a separate project from the
extension) join `requirements-v2.txt`.

## Files

| File | Description |
|------|-------------|
| `schema.sql` | Listing 6-1: `CREATE EXTENSION vector` and the `graph` schema (`graph.nodes`, `graph.edges`) |
| `build.py` | Listing 6-2: fills `graph.nodes` and `graph.edges` from the dbt manifest |
| `impact.sql` | Listing 6-4: recursive SQL that walks what uses a column and what is built on it, skipping LLM-extracted edges |
| `impact.py` | Impact walks: Listing 6-4 for columns, `graph.impact` for a node |
| `embed.py` | Listing 6-5: Ollama embeddings (`qwen3-embedding:0.6b`) into pgvector columns |
| `search.py` | Listing 6-6: hybrid `search_catalog`, full-text plus vector, fused with reciprocal rank fusion (RRF) |
| `retrieval_eval.py` | Listing 6-7: scores full-text, vector and hybrid search on the labelled retrieval set (Table 6-3) |
| `extract.py` | Listing 6-8: Gemma extracts `MENTIONS` edges from runbooks and docs. Not a scored truth |
| `communities.py` | Listing 6-9: Louvain communities (seed 42), one Gemma summary per community, embedded |
| `explore.py` | Listing 6-10: local search, a vector seed on `graph.nodes`, then 1 to 2 hops with a recursive walk and cycle check |
| `global_search.py` | Listing 6-12: global search, map over the closest community summaries, then reduce |
| `check_edges.py` | Listing 6-13: scores extracted edges against the deterministic graph, which is a free answer key for relationship hallucination |
| `tests/` | `test_impact.py` compares the Postgres walk with `Lineage` on c01, c02, c03, c06 and c07, and NetworkX on c01; `test_check_edges.py` checks that a copied walk passes and an invented edge is flagged |

Listing 6-3 is the join tests in `opspulse_dbt/models/staging/_sources.yml`,
6-11 is an example query to run in Trino, and 6-14 is the `ch06` level in
`scoreboard/levels.yaml`.

## What the chapter builds

- **A context graph in Postgres:** models, columns, semantic models,
  entities and metrics, plus the three tested join edges between devices,
  tickets, CRM accounts and customers.
- **Deterministic edges first:** manifest and test edges are true by
  construction; model extraction covers only text with no structured source
  (15 document `MENTIONS` edges in 494.7 s).
- **Impact walks:** recursive SQL with a cycle check, tested against
  `Lineage` and NetworkX.
- **Hybrid retrieval:** full-text and vector ranks fused by RRF in the same
  database, scored on a labelled set (Table 6-3).
- **GraphRAG as a pattern:** Louvain communities in NetworkX feed global
  search; Table 6-4 says when to use local search, global search or graph
  traversal.
- **Hallucination check:** a claimed edge between two platform nodes is
  looked up in the deterministic graph.
- **Scoreboard level:** `ch06` in `scoreboard/levels.yaml` is `ch05` plus
  `explore_graph`. The agent stays at L0.
