---
name: opspulse-metric-definitions
description: >-
  Use when a task touches "active customers", one of the
  active_customers_* metrics, or a model they are built on. Gives the
  four team definitions, the company definition and the MetricFlow
  metric for each.
---

# The definitions

All windows end on 2026-06-30. Each metric is in
`opspulse_dbt/models/semantic/semantic_models.yml`.

| Metric | Team | Counts a customer with |
|---|---|---|
| `active_customers_sales_ops` | Sales ops | any order since 2026-04-01 |
| `active_customers_finance` | Finance | a `PAID` order since 2026-04-01 |
| `active_customers_product` | Product analytics | a telemetry event since 2026-06-01; events with a NULL timestamp (about 4% of the feed) do not count |
| `active_customers_customer_success` | Customer success | a support ticket created since 2026-06-01 |
| `active_customers` | Company (owner: finance) | the finance rule, agreed at the executive review |

# Rules

1. Answer a count with `query_metrics` on the named metric, not with
   hand-written SQL. The four team counts all differ, and all four are
   correct for their own definition.
2. If a task says "active customers" without a team, use
   `active_customers` and say so.
3. Do not change a metric's filter, its measure or the model under it to
   make two counts agree. Call `get_lineage` first, and report the
   dependants instead.
