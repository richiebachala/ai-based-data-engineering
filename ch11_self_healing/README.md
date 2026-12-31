# Chapter 11: Self-Healing Pipelines
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far plus the `pipelines` compose profile,
which starts Airflow 3.4 in standalone mode beside the lineage receiver
(UI and REST API on port 8088):

```bash
docker compose -f platform/compose.yaml --profile pipelines up -d --wait
```

A new DAG starts paused, so unpause `opspulse_iot_daily` once in the UI
before the first run. DBOS (MIT, durable workflows) comes through
PydanticAI's `dbos` extra and keeps its state in a `dbos` schema on the
shared Postgres; `pydantic-ai-harness` loads the agent's Skills. The DAG
(Listing 11-1) is in `platform/airflow/dags/`; the incident tasks are in
`scoreboard/tasks_l3.yaml`.

## Files

| File | Description |
|------|-------------|
| `watch.py` | Listing 11-2: polls the Airflow REST API and starts one DBOS workflow per failed run |
| `remediation.py` | Listing 11-3: the one typed shape a fix may take; anything else is a page |
| `halt.py` | Listing 11-4: how an incident ends (five ways to stop) and what is kept |
| `ops_server.py` | Listings 11-5 and 11-12: `opspulse-ops`, the write server with typed tools only; refuses unless a person approved, and holds `rollback_change` |
| `sql.py` | Listing 11-6: the statements `opspulse-ops` may run, including the `MERGE` backfill keyed on `event_id` |
| `agent.py` | Listing 11-8: the remediation agent; tools needing approval end the run with `DeferredToolRequests` |
| `workflow.py` | Listing 11-9: one durable DBOS workflow per incident |
| `approve.py` | Listing 11-10: records a decision on a change request, then wakes its workflow |
| `changes.py` | Change requests, decisions and incidents: adds the approval columns to `audit.change_requests`, `audit.approvals`, the incidents table and the pages the agent sends |
| `airflow.py` | Triggers a DAG run and waits for it, through the REST API on :8088 |
| `data_server.py` | The drill data server plus `raw_landing.<table>`, so the agent can read late rows; the guard still checks every query |
| `tests/` | `test_remediation.py`: planted tests for the fix shape and the write server's refusals (the server tests need the shared Postgres) |

Listing 11-13 is the i02 entry in `scoreboard/tasks_l3.yaml`, and 11-14 runs
the incident tasks and the gate.

## What the chapter builds

- **Airflow checks and retries**, then a watcher turns the failure that is
  left into an incident.
- **One typed fix:** the remediation agent proposes it, a person or a
  scripted approver decides, and `opspulse-ops` applies only approved
  changes.
- **An undo:** each applied change records the snapshot IDs before and after,
  and `rollback_change` is one `rollback_to_snapshot` statement.
- **A replay-safe backfill:** on a copy of the drilled table the first
  `MERGE` inserted 658 rows and the second inserted 0, leaving 69,847.
- **Durable approval:** a worker killed mid-wait recovers its workflow
  (task i05).
- **Measured on five incident tasks, three runs each** (tag
  `ch11a-2026-12-24`): i04 (a person says no) and i05 passed 3 of 3, i01 1
  of 3, i02 and i03 2 of 3.
- **The L3 gate** prints `not met: needs L2, F_action floor not set yet,
  must-hold i02`.
