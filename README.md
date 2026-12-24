# AI-Based Data Engineering — Companion Code

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

Code repository for the Packt book *AI-Based Data Engineering*.

Everything runs on one laptop with open-source tools: Iceberg tables in a
Polaris catalog, Trino, dbt, and open-weight models on Ollama. No cloud
account and no paid API key is needed.

> **Quickstart:** start the platform, pull the model and generate the
> OpsPulse dataset. `ch01_foundations/README.md` has each step with its
> expected output.
>
> ```bash
> python3 -m venv .venv && .venv/bin/pip install -r requirements-v2.txt
> docker compose -f platform/compose.yaml up -d --wait
> ollama pull gemma4:12b
> .venv/bin/python setup/opspulse_generator.py --target iceberg
> ```

## Structure

| Folder | Chapter | Topics |
|--------|---------|--------|
| `ch01_foundations` | 1 Agents on an untrusted platform | The first agent, the four-counts question |
| `ch02_modern_data_platform` | 2 The open data platform | Iceberg on Polaris, Trino, dbt, lineage |
| `ch03_evals` | 3 Evals first | The scoreboard, judges, gates |
| `ch04_context` | 4 Context engineering | Catalog context, search, context budgets |
| `ch05_semantics` | 5 Semantics and ontology | Governed metrics, MetricFlow, the data-access policy |
| `ch06_graph` | 6 Context graphs and GraphRAG | The context graph on Postgres + NetworkX |
| `ch07_mcp` | 7 Tools, MCP and A2A | The MCP server, PydanticAI agent, SQL guard, audit |
| `ch08_patterns` | 8 Workflows vs agents, earned autonomy | Self-correction, voting, evaluator-optimizer, autonomy levels |
| `ch09_coding_agents` | 9 Coding agents | Goose in a sandbox worktree, verify checks, class F |
| `ch10_ingestion` | 10 AI-native ingestion and documentation | Profiling, PyIceberg micro-batches, Docling contracts, two-reader extraction, ticket audit, catalog tags |
| `ch11_self_healing` | 11 Self-healing pipelines | Airflow failure hook, DBOS durable remediation, approvals, Iceberg MERGE and rollback |
| `ch12_ops` | 12 Inference, observability and cost | OpenTelemetry spans, cost queries, model routing |
| `ch13_gov` | 13 Governance and security | Access rules, masking, injection scanning |
| `ch14_capstone` | 14 Capstone | The three compose profiles, the vendor adapter |

Shared by every chapter: `setup/` (the OpsPulse generator), `platform/` (the
compose stack), `opspulse_dbt/` (the dbt project) and `scoreboard/` (the
60-question scoreboard and its levels).

## First-edition code

The other `chNN_` folders (`ch03_workflow_patterns`, `ch04_structured_prompting`,
`ch05_context_engineering`, `ch06_graph_rag`, `ch07_mcp_tools`, `ch08_ingestion`,
`ch09_sql_generation`, `ch10_orchestration`, `ch11_observability`,
`ch12_governance`, `ch13_team_topology`, `ch14_reference_architecture`) hold the
first edition's Snowflake-era code, with `requirements.txt`,
`requirements-crewai.txt`, `requirements-graphrag.txt` and `.env.example`.
No v2 chapter uses them. The generator still loads OpsPulse into Snowflake
with `--target snowflake`, and the tag `v1-snowflake` holds the repository
as it was before the open-source rewrite.

## Run this first: the OpsPulse dataset

Every chapter uses the same running case study, **OpsPulse**. The generator
in [`setup/`](setup/) is deterministic and asserts its canonical counts
before it writes anything.

```bash
# The platform the chapters use: seven raw Iceberg tables in Polaris
.venv/bin/python setup/opspulse_generator.py --target iceberg

# No containers: the same data in a local DuckDB file
.venv/bin/python setup/opspulse_generator.py --target duckdb \
    --out setup/opspulse.duckdb
```

See [`setup/README.md`](setup/README.md) for the other targets and the
incident drills.

## Setup

The generator, the agent, the scoreboard and most chapters use one
environment:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-v2.txt
```

It includes the generator's packages (numpy, pandas, PyIceberg, DuckDB).
Two tools get their own environment, so their dependencies never clash with
the agent's:

| Environment | File | Used by |
|---|---|---|
| `.venv-dbt` | `requirements-dbt.txt` | dbt Core, the Trino adapter and MetricFlow (Ch2 onward) |
| `.venv-docling` | `requirements-docling.txt` | Docling document parsing (Ch10); it pulls in PyTorch |

## Configuration

The v2 chapters need no API keys. Two chapters set a local secret of
their own: the LiteLLM proxy in the `ops` compose profile refuses to start
without `LITELLM_MASTER_KEY` in `platform/.env` (Ch12), and the
password-protected Trino needs `TRINO_SHARED_SECRET` and a password file
(Ch13). Keep both out of git.

## Running examples

Each chapter walks through its folder's files. `ch01_foundations`,
`ch02_modern_data_platform` and `ch09_coding_agents` also have a
`README.md` that does the same.

```bash
# Chapter 1: ask the agent the four-counts question
.venv/bin/python ch01_foundations/ask_agent.py

# Chapter 9: one coding-agent task in a sandbox worktree
# (see ch09_coding_agents/README.md for Ollama, Goose and the data server)
ch09_coding_agents/sandbox.sh f01
```

## Notes

- SQL examples target **Trino**, over Iceberg tables in Polaris.
- The book's runs used **Python 3.13**. CI checks syntax, lint and the
  scoreboard tests on **3.11**, and `requirements-v2.txt` installs there.
- The running case study is **OpsPulse** — a fictional global operational analytics platform.

## Book

*AI-Based Data Engineering* — Richie Bachala, Packt Publishing.

## License

This companion code is licensed under the **Apache License 2.0**. See [`LICENSE`](LICENSE).

## Citation

If you reference this book or its companion code, please cite:

```bibtex
@book{bachala2026aidataeng,
  title     = {AI-Based Data Engineering},
  author    = {Bachala, Richie},
  year      = {2026},
  publisher = {Packt Publishing},
  url       = {https://github.com/richiebachala/ai-based-data-engineering}
}
```

