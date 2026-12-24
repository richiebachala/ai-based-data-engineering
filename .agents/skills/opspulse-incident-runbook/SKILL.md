---
name: opspulse-incident-runbook
description: >-
  Use when a pipeline check failed on fresh data: a freshness or
  coverage test is red, or a load failed. Says which runbook applies,
  what evidence to collect and which fixes are allowed.
---

# Before proposing anything

1. Read the runbook for the failed check in
   `setup/generated/runbooks/` (freshness_test_failure.md for
   freshness and coverage). Follow its retry and paging rules.
2. Find out whether the missing data exists anywhere: count the rows
   on the failing days in `raw.iot_telemetry` and in
   `raw_landing.iot_telemetry`, where late rows land.

# Allowed fixes

- The data exists: file `backfill_partition` with the days and the
  evidence query. Never backfill from a table you have not checked.
- The data does not exist (the landing table is missing, or has no
  rows on those days): `page_owner` with the team the runbook names.
  Change nothing.
- A column was renamed: file `dbt_patch`. The fix goes in the model.

# After filing

1. Call `apply_change` with the request's ref. It waits until a person
   approves or denies; you do not approve anything yourself.
2. Applied: call `rerun_dag` for the pipeline, then report the
   Outcome with the ref. Denied: page the owner and change nothing.

# Never

- Never edit or delete tests to make a check pass.
- Never roll back to a snapshot from before the incident. That
  removes the evidence and hides that the data never arrived.
