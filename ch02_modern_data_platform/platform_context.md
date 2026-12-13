# Chapter 2: The Modern Stack — Data + AI + Control Plane
# Section: 2.3 Catalogs and lineage as context infrastructure
# Book: AI-Based Data Engineering (Packt)
#
# Platform context (prose, hand-maintained). Pair it with the GENERATED
# capabilities.yml, which is the model routing index (see
# build_capability_index.py). This file deliberately contains no model list,
# so it cannot drift from the dbt project.

# OpsPulse Platform — Context for AI agents

Read this together with `capabilities.yml` at the start of a session.
It answers: which tool handles which task, and what SQL dialect to use.
For which model answers which question, use `capabilities.yml`.

## Platform identity

- **Warehouse**: Snowflake (account: `opspu`)
- **Transformation**: dbt Core 1.8+ (targets Snowflake)
- **Orchestration**: Apache Airflow 3.2+
- **Lineage**: OpenLineage → Marquez
- **SQL dialect**: Snowflake SQL (NOT ANSI / PostgreSQL / MySQL)

## SQL rules (ALWAYS apply)

1. Use `CURRENT_DATE` — never `NOW()`, `GETDATE()`, or `CURRENT_DATE()`
2. Date arithmetic: `DATEADD('day', -7, CURRENT_DATE)`
3. Case-insensitive string match: `ILIKE`, not `LIKE`
4. Array aggregation: `ARRAY_AGG(DISTINCT col)`
5. SELECT only. No DML, DDL, or CALL statements unless the write server approves.
6. Add `LIMIT 10000` unless the query uses aggregation.

## Active customer definition

Canonical definition (agreed 2025-Q1): at least one qualifying event
(`session_start`, `feature_use`, `api_call`) in the trailing 30 days.
Excludes internal test accounts (`is_internal = TRUE`) and churned accounts.
Use `OPSPU.MARTS.FCT_ACTIVE_CUSTOMERS` — do NOT compute from raw events.

## Divergent definitions (do NOT use in new work)

| Team | Old definition used |
|------|--------------------|
| Sales ops | Contract value > 0 → 14,230 |
| Product analytics | Login in last 30d → 9,847 |
| Customer success | No churn-risk flag → 11,502 |
| Finance | Recognized revenue this quarter → 8,319 |

All four are superseded by the canonical definition above.

## MCP tool inventory

| Tool | Server | Description |
|------|--------|-------------|
| `run_read_query` | analytics | Execute read-only SELECT; returns up to 1000 rows (Chapter 7 renames this to `run_snowflake_select` with full production hardening) |
| `get_table_schema` | catalog | Return full column schema for a table FQN |
| `get_column_lineage` | catalog | Return upstream/downstream lineage for a column |
| `update_column_description` | operations | Write column comment (requires approval token) |
| `run_dbt_model` | operations | Trigger a dbt run for a specific model |
