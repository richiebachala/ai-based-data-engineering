# opspulse_dbt/

The OpsPulse dbt project on Trino. It turns the raw Iceberg tables into
tested staging views and marts, declares the governed metrics for MetricFlow,
and writes `target/manifest.json`, which the lineage tool and the scoreboard
read.

dbt runs in its own environment, separate from `.venv`:

```bash
python3 -m venv .venv-dbt
.venv-dbt/bin/pip install -r requirements-dbt.txt
```

## Build

With the platform up and the OpsPulse data loaded (`setup/`), from the
repository root:

```bash
.venv-dbt/bin/dbt build --project-dir opspulse_dbt \
  --profiles-dir opspulse_dbt
```

`profiles.yml` has two targets. `dev` is the default. `agent` is the coding
agent's sandbox in Chapter 9. Staging and marts carry their own schema names,
so a sandbox build also needs a suffix to stay out of the shared schemas:

```bash
.venv-dbt/bin/dbt build --project-dir opspulse_dbt \
  --profiles-dir opspulse_dbt --target agent --vars '{schema_suffix: _agent}'
```

That build lands in `staging_agent` and `marts_agent`, and models with no
schema of their own in `analytics_agent`. Incident drills use the same
variable (`_raw_drill`, Chapter 2).

## Layout

| Path | What |
|---|---|
| `models/staging/` | Views over the raw tables, with sources and tests (Chapter 2) |
| `models/marts/` | Tables built from staging, plus the MetricFlow time spine |
| `models/semantic/` | Semantic models and metrics for MetricFlow (Chapter 5) |
| `models/exposures.yml` | Who consumes the marts, for impact questions (Chapter 6) |
| `models/docs.md` | Doc blocks the descriptions reuse, such as the four active-customer definitions |
| `tests/` | Singular tests: IoT coverage and freshness, ticket-body checks |
| `macros/` | `generate_schema_name`: a custom schema plus `schema_suffix` |
| `docs/capabilities.yml` | Per model: owner, the question it answers, freshness SLA, known gaps (Chapter 2) |

Tests are declared under `data_tests:`, which needs dbt 1.8 or later; this
project installs dbt Core 1.10 or later, below 2.0 (tested on 1.12.8).
