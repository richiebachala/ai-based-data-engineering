# Chapter 5: Semantics and Ontology
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far and the dbt project in `opspulse_dbt/`.
The semantic layer is MetricFlow (Apache-2.0), run locally through its `mf`
command-line tool against Trino, with no hosted service. It is installed in
the dbt virtual environment (`.venv-dbt`) with the `dbt-metricflow[dbt-trino]`
extra; `[trino]` installs nothing useful. Run `mf` from inside
`opspulse_dbt/` with `DBT_PROFILES_DIR` set to that directory.

## Files

| File | Description |
|------|-------------|
| `export_ossie.py` | Listing 5-7: exports the OpsPulse semantic manifest to Apache Ossie YAML with the converter that ships in MetricFlow 0.210+ (it still calls the format OSI). Run `dbt parse` first, then `.venv-dbt/bin/python ch05_semantics/export_ossie.py > opspulse.ossie.yaml` |

The metrics themselves (Listings 5-1 and 5-6) are in
`opspulse_dbt/models/semantic/semantic_models.yml`; the tool check
(Listing 5-4) is in `scoreboard/tools.py`.

## What the chapter builds

- **Metrics as code:** all four active-customer definitions live in
  MetricFlow, and dimensions such as `region` and `segment` come free once
  entities connect the tables.
- **The agent calls metrics, not SQL:** `list_metrics` and `query_metrics`,
  with a data access policy in the system prompt (Listing 5-5).
- **Clarify is a skill:** when a question has no single answer, the agent
  asks which definition.
- **A first ontology:** the semantic models' entities double as one.
- **The business decides, the platform enforces:** a fifth metric,
  `active_customers`, records the company definition with finance as owner.
- **Ossie export:** four datasets, all five metrics and six relationships;
  the `owner: finance` field does not survive the conversion.
- **A measured policy bug:** the first policy asked questions it did not
  need to; the revised rule 3 (Listing 5-8) recovered most of class A, and
  v07 still asked in two of three runs.
- **Scoreboard level:** `ch05` in `scoreboard/levels.yaml` adds the metric
  tools, the policy and the company definition to `ch04`. The agent stays
  at L0.
