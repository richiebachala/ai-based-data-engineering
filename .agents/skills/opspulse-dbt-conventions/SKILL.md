---
name: opspulse-dbt-conventions
description: >-
  Use when adding or changing an OpsPulse dbt model, its YAML or its
  tests. Gives the staging layout, naming, test placement and a
  scaffold script that writes a correct starting point.
---

# Adding a staging model

1. Run `python .agents/skills/opspulse-dbt-conventions/scripts/
   scaffold.py <source_table>`. It writes the model with every
   source column named, and a YAML entry with a description slot
   for each column.
2. Fill in the descriptions from the source's own descriptions in
   `models/staging/_sources.yml`. Do not invent meanings.
3. Add key tests under `data_tests:` on the key column. For a
   `relationships` test, put `to:` and `field:` under `arguments:`.
4. Build with the sandbox command from AGENTS.md and fix what fails.

# Changing an existing model

Call `get_lineage` on the model first. If a semantic model or a
metric depends on a column you are changing, stop and report the
dependants instead of changing it.
