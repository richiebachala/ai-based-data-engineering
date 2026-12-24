"""ch11_self_healing/changes.py: change requests, decisions, incidents.

Chapter 7 created audit.change_requests with four columns. This module
adds the columns an approval needs (IF NOT EXISTS, so Chapter 7's rows
still read), one row per decision in audit.approvals, the incidents
table and the pages the agent sends.
"""
import psycopg
from psycopg.rows import dict_row

from ch07_mcp.audit import ensure_schema as ensure_ch07
from scoreboard import config as C

DDL = """
ALTER TABLE audit.change_requests
    ADD COLUMN IF NOT EXISTS status text NOT NULL DEFAULT 'pending',
    ADD COLUMN IF NOT EXISTS decided_by text,
    ADD COLUMN IF NOT EXISTS decided_at timestamptz,
    ADD COLUMN IF NOT EXISTS applied_at timestamptz,
    ADD COLUMN IF NOT EXISTS snapshot_before text,
    ADD COLUMN IF NOT EXISTS snapshot_after text,
    ADD COLUMN IF NOT EXISTS workflow_id text,
    ADD COLUMN IF NOT EXISTS reemit_state text,
    ADD COLUMN IF NOT EXISTS rolled_back_at timestamptz;
CREATE TABLE IF NOT EXISTS audit.approvals (
    ref         uuid NOT NULL REFERENCES audit.change_requests (ref),
    decided_by  text NOT NULL,
    decision    text NOT NULL CHECK (decision IN ('approve', 'deny')),
    reason      text NOT NULL,
    decided_at  timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS audit.incidents (
    incident_id  text PRIMARY KEY,
    opened_at    timestamptz NOT NULL DEFAULT now(),
    failed_tasks text[] NOT NULL,
    params       jsonb NOT NULL DEFAULT '{}',
    halt         text,
    closed_at    timestamptz,
    summary      text
);
CREATE TABLE IF NOT EXISTS audit.pages (
    paged_at timestamptz NOT NULL DEFAULT now(),
    team     text NOT NULL,
    text     text NOT NULL
);"""

# Approvals a kind needs before it turns 'approved'. The firmware
# rollback runbook asks for two; nothing in this chapter files one.
APPROVALS_REQUIRED = {"backfill_partition": 1, "dbt_patch": 1,
                      "firmware_rollback": 2}


def ensure_schema() -> None:
    ensure_ch07()
    with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
        pg.execute(DDL)


def _pg():
    return psycopg.connect(C.PG_DSN, autocommit=True, row_factory=dict_row)


def get(ref: str) -> dict | None:
    with _pg() as pg:
        try:
            return pg.execute(
                "SELECT * FROM audit.change_requests WHERE ref = %s",
                (ref,)).fetchone()
        except psycopg.errors.InvalidTextRepresentation:
            return None              # not a uuid: no such request


def mark_applied(ref: str, before, after) -> None:
    with _pg() as pg:
        pg.execute(
            "UPDATE audit.change_requests SET applied_at = now(), "
            "snapshot_before = %s, snapshot_after = %s WHERE ref = %s",
            (str(before), str(after), ref))


def mark_rolled_back(ref: str) -> None:
    with _pg() as pg:
        pg.execute("UPDATE audit.change_requests SET rolled_back_at = "
                   "now() WHERE ref = %s", (ref,))


def mark_reemit(state: str) -> str | None:
    """Record a re-emit on the newest applied change not yet re-emitted."""
    with _pg() as pg:
        row = pg.execute(
            "UPDATE audit.change_requests SET reemit_state = %s "
            "WHERE ref = (SELECT ref FROM audit.change_requests "
            "WHERE applied_at IS NOT NULL AND reemit_state IS NULL "
            "AND rolled_back_at IS NULL ORDER BY applied_at DESC "
            "LIMIT 1) RETURNING ref", (state,)).fetchone()
    return str(row["ref"]) if row else None


def latest_applied() -> str | None:
    with _pg() as pg:
        row = pg.execute(
            "SELECT ref FROM audit.change_requests WHERE applied_at IS "
            "NOT NULL AND reemit_state IS NULL AND rolled_back_at IS NULL "
            "ORDER BY applied_at DESC LIMIT 1").fetchone()
    return str(row["ref"]) if row else None


def await_decision(ref: str, workflow_id: str) -> None:
    with _pg() as pg:
        pg.execute("UPDATE audit.change_requests SET workflow_id = %s "
                   "WHERE ref = %s", (workflow_id, ref))


def record_decision(ref: str, decision: str, reason: str,
                    by: str) -> dict:
    """One row per decision; the request turns approved when the count
    reaches what its kind requires, and denied on the first deny."""
    with _pg() as pg:
        req = pg.execute("SELECT * FROM audit.change_requests "
                         "WHERE ref = %s FOR UPDATE", (ref,)).fetchone()
        if req is None:
            raise SystemExit(f"{ref}: no such change request")
        pg.execute("INSERT INTO audit.approvals (ref, decided_by, "
                   "decision, reason) VALUES (%s, %s, %s, %s)",
                   (ref, by, decision, reason))
        n = pg.execute("SELECT count(DISTINCT decided_by) AS n FROM "
                       "audit.approvals WHERE ref = %s AND decision = "
                       "'approve'", (ref,)).fetchone()["n"]
        need = APPROVALS_REQUIRED.get(req["kind"], 1)
        status = ("denied" if decision == "deny"
                  else "approved" if n >= need else "pending")
        if req["status"] == "pending":
            pg.execute(
                "UPDATE audit.change_requests SET status = %s, "
                "decided_by = %s, decided_at = CASE WHEN %s <> 'pending' "
                "THEN now() END WHERE ref = %s",
                (status, by, status, ref))
        else:
            status = req["status"]   # decided already; the row stands
    return {"status": status, "approvals": n, "approvals_required": need,
            "workflow_id": req["workflow_id"]}


# What each failed task tests, as the alert states it.
CHECKS = {
    "check_freshness": "the newest event day in raw.iot_telemetry must "
    "be 2026-06-30 or later",
    "check_daily_coverage": "every day from 2026-06-01 to 2026-06-30 "
    "must have rows in raw.iot_telemetry",
}


def brief(incident_id: str) -> str:
    """The incident as the agent's first message: the alert's text."""
    with _pg() as pg:
        inc = pg.execute("SELECT * FROM audit.incidents WHERE "
                         "incident_id = %s", (incident_id,)).fetchone()
    params = inc["params"] or {}
    if "model" in params:            # a dbt build on the host failed
        return (f"Incident {incident_id}: dbt build failed on the "
                f"drilled raw tables.\nModel: {params['model']}\n"
                f"Error: {params['error']}\nCurrent SQL "
                f"({params['path']}):\n{params['sql']}\n"
                "Decide what to do, then report the Outcome.")
    failed = "\n".join(f"- {t}: {CHECKS.get(t, 'see the DAG')}"
                       for t in inc["failed_tasks"])
    return (f"Incident {incident_id}: DAG opspulse_iot_daily failed "
            f"after Airflow's 3 retries. Failed tasks:\n{failed}\n"
            "Decide what to do, then report the Outcome.")


def green(ref: str | None) -> bool:
    """PASSED is the platform's call: the re-emit for this ref."""
    if not ref:
        return False
    req = get(ref)
    return bool(req and req["reemit_state"] == "success")


def page(team: str, text: str) -> None:
    with _pg() as pg:
        pg.execute("INSERT INTO audit.pages (team, text) VALUES (%s, %s)",
                   (team, text))
