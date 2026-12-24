# Chapter 2: The Open Data Platform
# Book: AI-Based Data Engineering (Packt)

Runs on the default compose services (RustFS, Postgres, Polaris, Trino and
the lineage receiver) with OpsPulse generated into `opspulse.raw`. dbt,
the Trino adapter and MetricFlow live in `.venv-dbt`:

```bash
python3 -m venv .venv-dbt
.venv-dbt/bin/pip install -r requirements-dbt.txt
```

## Files

| File | Description |
|------|-------------|
| `three_engines.py` | Listing 2-1: count `raw.iot_telemetry` from Trino, PyIceberg and DuckDB |
| `iceberg_time_travel.sql` | Listings 2-2 and 2-3: scratch `sandbox.telemetry` snapshots and `ADD COLUMN` (Trino) |
| `build_capability_index.py` | Listing 2-15. Run from `opspulse_dbt/` after a build: writes `opspulse_dbt/docs/capabilities.yml` from `config.meta.capability`; exits 1 on a missing `question`/`freshness_sla` or an unknown MetricFlow metric |
| `capabilities.yml` | v1 code: a copy of the capability index for the first edition's MCP examples; not used here |
| `lineage_openlineage.py` | v1 code: OpenLineage events from the Python client; v2 emits them with `dbt-ol`; not used here |
| `platform_context.md` | v1 code: hand-maintained prose context; not used here |
| `mcp_server_intro.py` | v1 code: an MCP catalog server on Snowflake; not used here (the v2 server is in `ch07_mcp/`) |

## What the chapter builds

- **One table, many engines:** the generator writes Iceberg tables with
  PyIceberg, Polaris tracks the current metadata file, and Trino, PyIceberg
  and DuckDB read the same `raw.iot_telemetry`.
- **Snapshots:** every Iceberg write is a snapshot you can query back to,
  and a column added later does not break an older reader.
- **The catalog:** Polaris holds the tables and the access roles.
- **dbt on Trino:** models, tests and contracts in `opspulse_dbt/`
  (`data_tests:` needs dbt 1.8+; test inputs nest under `arguments:` from
  1.10.5).
- **Lineage the agent can query:** `dbt-ol` posts OpenLineage events to the
  lineage receiver (`platform/receivers/lineage_receiver.py`, host port
  15000), and `scoreboard/lineage.py` answers `get_lineage` from the dbt
  manifest.
- **Exposures:** Listing 2-14 registers the weekly executive review as a
  dbt exposure, so `get_lineage` downstream of `active_customers_finance`
  names `exposure.executive_review`. The file `opspulse_dbt/models/exposures.yml`
  is added at print freeze.
- **Measure it:** scoreboard level `ch02` in `scoreboard/levels.yaml` is
  `ch01` plus the `get_lineage` tool.
