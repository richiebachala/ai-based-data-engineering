# Chapter 2: The Modern Stack — Data + AI + Control Plane
# Book: AI-Based Data Engineering (Packt)

## Files

| File | Description |
|------|-------------|
| `three_engines.py` | Listing 2-1: count `raw.iot_telemetry` from Trino, PyIceberg and DuckDB |
| `iceberg_time_travel.sql` | Listings 2-2 and 2-3: scratch `sandbox.telemetry` snapshots and `ADD COLUMN` (Trino) |
| `lineage_openlineage.py` | OpenLineage 1.x (`event_v2`) emission for ingestion, transformation and failure events |
| `build_capability_index.py` | Listing 2-15. Run from `opspulse_dbt/` after a build: writes `opspulse_dbt/docs/capabilities.yml` from `config.meta.capability`; exits 1 on a missing `question`/`freshness_sla` or an unknown MetricFlow metric |
| `capabilities.yml` | Copy of `opspulse_dbt/docs/capabilities.yml` for the v1 MCP examples; regenerate it, do not edit by hand |
| `platform_context.md` | Hand-maintained prose context: SQL dialect rules, canonical definitions, tool inventory |
| `mcp_server_intro.py` | Minimal MCP catalog server (official SDK v2 `MCPServer`) introducing the MCP pattern (full stack in Ch07) |

## Key concepts

- **Two-engine convergence**: Snowflake (governed consumption) + Databricks (upstream production) connected via Apache Iceberg
- **Horizon Catalog** governs Snowflake-native tables; **Open Catalog** (Apache Polaris) exposes cross-engine Iceberg tables via REST
- **Time travel**: every Iceberg write creates a snapshot; pin with `AT (VERSION => id)`, and **tag** snapshots you must keep (expiry deletes untagged ones after 5 days by default)
- **Catalog as runtime context**: agents query `INFORMATION_SCHEMA` before acting, not after
- **MCP** (Model Context Protocol, Anthropic Nov 2024): standard interface for agent tool calls (deep coverage in Ch07)

## OpsPulse platform decision

```
Databricks → Kafka → Spark Streaming → Iceberg (object storage)
                                             ↓
                               Snowflake (governed SQL + Cortex AI)
                               Snowflake Horizon Catalog (governance)
                               Open Catalog / Polaris (cross-engine)
```

## dbt exposures (YAML in book)

The chapter includes `models/exposures.yml` defining:
- `inventory_ops_dashboard` — downstream of `fct_inventory_exposure`
- `churn_risk_ml_feature_pipeline` — downstream of `fct_active_customers`

The book lists the full exposures YAML.
