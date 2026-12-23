# AI-Based Data Engineering — Companion Code

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Runs on Snowflake free trial](https://img.shields.io/badge/Snowflake-free_trial_ready-29B5E8.svg)](https://signup.snowflake.com/)

Code repository for the Packt book *AI-Based Data Engineering*.

> **Quickstart (no account, ~2 min):** generate the OpsPulse dataset locally and run
> the Chapter 1 example — see [Run this first](#run-this-first--the-opspulse-dataset).
>
> ```bash
> pip install -r setup/requirements-setup.txt
> python setup/opspulse_generator.py --target duckdb --out setup/opspulse.duckdb
> python ch01_foundations/ai_readiness_checklist.py
> ```

## Structure

| Folder | Chapter | Topics |
|--------|---------|--------|
| `ch01_foundations` | 1 Agents on an untrusted platform | The first agent, AI-readiness checklist |
| `ch02_modern_data_platform` | 2 The open data platform | Iceberg on Polaris, Trino, dbt, lineage |
| `ch03_evals` | 3 Evals first | The scoreboard, judges, gates |
| `ch04_context` | 4 Context engineering | Catalog context, search, context budgets |
| `ch05_semantics` | 5 Semantics and ontology | Governed metrics, MetricFlow, the data-access policy |
| `ch06_graph` | 6 Context graphs and GraphRAG | The context graph on Postgres + NetworkX |
| `ch07_mcp` | 7 Tools, MCP and A2A | The MCP server, PydanticAI agent, SQL guard, audit |
| `ch08_patterns` | 8 Workflows vs agents, earned autonomy | Self-correction, voting, evaluator-optimizer, autonomy levels |
| `ch09_coding_agents` | 9 Coding agents | Goose in a sandbox worktree, verify checks, class F |
| `ch10_ingestion` | 10 AI-native ingestion and documentation | Profiling, PyIceberg micro-batches, Docling contracts, two-reader extraction, ticket audit, catalog tags |
| `ch12_ops` | 12 Inference, observability and cost | OpenTelemetry spans, cost queries, model routing |
| `ch13_gov` | 13 Governance and security | Access rules, masking, injection scanning |
| `ch14_capstone` | 14 Capstone | The three compose profiles, the vendor adapter |

Chapter 11 (self-healing pipelines) has no folder yet; its code is still to be
written.

Shared by every chapter: `setup/` (the OpsPulse generator), `platform/` (the
compose stack), `opspulse_dbt/` (the dbt project) and `scoreboard/` (the
60-question scoreboard and its levels).

The other `chNN_` folders (`ch03_workflow_patterns`, `ch04_structured_prompting`,
`ch05_context_engineering`, `ch06_graph_rag`, `ch07_mcp_tools`, `ch08_ingestion`,
`ch09_sql_generation`, `ch10_orchestration`, `ch11_observability`,
`ch12_governance`, `ch13_team_topology`, `ch14_reference_architecture`) hold the
first edition's Snowflake-era code. No v2 chapter uses them.

## Run this first — the OpsPulse dataset

Every chapter uses the same running case study, **OpsPulse**. Before running any
example, generate the dataset with the script in [`setup/`](setup/). There are two
runnability tiers:

- **Tier A — zero account (local):** generates OpsPulse into a local DuckDB file. No
  Snowflake account, no API keys required to explore the data.
- **Tier B — Snowflake free trial:** loads the same OpsPulse dataset into Snowflake so
  the SQL / Cortex / dbt chapters run against real tables.

```bash
# Tier A — local DuckDB (fastest path)
pip install -r setup/requirements-setup.txt
python setup/opspulse_generator.py --target duckdb --out setup/opspulse.duckdb

# Tier B — load into Snowflake (uses your .env credentials)
python setup/opspulse_generator.py --target snowflake
```

See [`setup/README.md`](setup/README.md) for the full quickstart.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Two chapters need their own environment because their libraries pin versions that
conflict with the main set:

| Chapter | File | Why separate |
|---|---|---|
| Ch3 CrewAI example | `requirements-crewai.txt` | crewai 1.x pins `mcp<2`; Ch7 uses `mcp` 2.x |
| Ch6 GraphRAG | `requirements-graphrag.txt` | graphrag 3.x and crewai 1.x pin incompatible `json-repair` |

```bash
python -m venv .venv-graphrag && source .venv-graphrag/bin/activate
pip install -r requirements-graphrag.txt
```

## Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
# edit .env with your keys
```

Required credentials:

```
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
SNOWFLAKE_ACCOUNT=
SNOWFLAKE_USER=
SNOWFLAKE_PASSWORD=
SNOWFLAKE_WAREHOUSE=
SNOWFLAKE_DATABASE=
NEO4J_URI=
NEO4J_AUTH=
JIRA_URL=
JIRA_EMAIL=
JIRA_TOKEN=
```

## Running examples

Each chapter folder has a `README.md` explaining its files. Most Python scripts are
importable modules; some have a `__main__` block for standalone execution.

```bash
# Chapter 1: score your data estate
python ch01_foundations/ai_readiness_checklist.py

# Chapter 4: run a structured prompt
python ch04_structured_prompting/data_engineering_prompt.py

# Chapter 9: one coding-agent task in a sandbox worktree
# (see ch09_coding_agents/README.md for Ollama, Goose and the data server)
ch09_coding_agents/sandbox.sh f01
```

## Notes

- Code snippets marked with `...` are illustrative stubs from the book text.
  Complete implementations are provided where the full code is shown in the book.
- All SQL examples target **Snowflake** syntax.
- All Python examples use **Python 3.10+**.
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

