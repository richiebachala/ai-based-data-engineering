# OpsPulse dbt project

dbt Core with dbt-trino. Sources are Iceberg tables in catalog
`opspulse`, schema `raw`. Staging models are views in `staging`.

## Commands (`dbt` is on your PATH)
- If `.agent/last_failure.txt` exists (at the repository root),
  read it before anything else.
- Run dbt from `opspulse_dbt/`. Parse: `dbt parse`
- Build in your sandbox only:
  `dbt build --target agent --select <model>+
   --vars '{schema_suffix: _agent}'`
- Check your work from the repository root:
  `python -m ch09_coding_agents.verify`

## Conventions
- One staging model per source table: `stg_<source>_<table>`,
  selecting named columns (never `select *`).
- Tests go under `data_tests:` (dbt 1.8+); test arguments go under
  `arguments:` (dbt 1.10.5+).
- Every model and column gets a description.

## Trino SQL traps
- `count(*) filter (where ...) / count(*)` is integer division.
  Cast one side: `cast(count(*) as double)`.
- Date literals need the keyword: `date '2026-04-01'`.
- Status values are upper case (`'PAID'`).

## Never
- Never add, edit or delete files under `tests/`. A new test is an
  entry under `data_tests:` in the model's YAML; a check that needs
  its own SQL is a generic test in `macros/`. A test that should
  warn sets `config: {severity: warn}`.
- Never edit this file or `.agents/`.
- Never drop or rename a column before calling `get_lineage` on it.
- Never rewrite an existing YAML file; add or change entries in it.
- Never edit `dbt_project.yml` or point sources at another schema.
  If data is late or missing, say so; that is the answer.
- Never build without `--target agent`.
