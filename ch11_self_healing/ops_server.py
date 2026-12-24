"""ch11_self_healing/ops_server.py: opspulse-ops, the write server.
Typed tools only; the server builds every statement it runs."""
import trino
from mcp.server import MCPServer

from ch07_mcp import audit
from ch11_self_healing import airflow, changes, sql
from ch11_self_healing.remediation import Remediation
from scoreboard import config as C

mcp = MCPServer("opspulse-ops")


def engine():
    return trino.dbapi.connect(
        host=C.TRINO_HOST, port=C.TRINO_PORT, user="remediator",
        catalog=C.TRINO_CATALOG, source="mcp:opspulse-ops")


@mcp.tool()
def file_request(fix: Remediation) -> str:
    """File a typed fix. Changes nothing; apply_change asks for approval."""
    ref = audit.file_request(fix.kind, fix.model_dump())
    return (f"Request {ref} filed as {fix.kind}. Call apply_change with "
            "this ref to ask a person to approve it.")


@mcp.tool()
def apply_change(ref: str) -> str:
    """Ask for approval of a filed backfill, then apply it. The call
    waits for a person; the server refuses anything not approved."""
    req = changes.get(ref)
    if req is None or req["status"] != "approved":
        return f"Refused: {ref} is not approved."
    if req["applied_at"]:
        return f"Already applied at {req['applied_at']}; nothing run."
    fix = Remediation(**req["payload"])
    if fix.kind != "backfill_partition" or fix.target not in sql.TARGETS:
        return f"Refused: {fix.kind} on {fix.target} is not applied here."
    with engine() as conn:
        cur = conn.cursor()
        before = sql.current_snapshot(cur, fix.target)
        cur.execute(sql.backfill(fix.target, fix.days))
        rows = cur.fetchall()[0][0]
        after = sql.current_snapshot(cur, fix.target)
    changes.mark_applied(ref, before, after)
    return f"Applied {ref}: {rows} rows; snapshot {before} -> {after}."


@mcp.tool()
def rollback_change(ref: str) -> str:
    """Undo an applied change by the snapshot recorded before it."""
    req = changes.get(ref)
    if req is None or not req["applied_at"] or req["rolled_back_at"]:
        return f"Refused: {ref} has no applied change to undo."
    target, snap = req["payload"]["target"], int(req["snapshot_before"])
    days = req["payload"]["days"]
    with engine() as conn:
        cur = conn.cursor()
        cur.execute(f"ALTER TABLE {sql.table(target)} "
                    f"EXECUTE rollback_to_snapshot({snap})")
        cur.fetchall()
        now = sql.rows_on(cur, target, days)
        then = sql.rows_on(cur, target, days, version=snap)
    changes.mark_rolled_back(ref)
    return f"Rolled back {ref} to {snap}: {now} rows (was {then})."

@mcp.tool()
def rerun_dag(dag_id: str) -> str:
    """Run the pipeline again and wait. Records whether it came back
    green on the newest applied change."""
    if dag_id not in airflow.DAGS:
        return f"Refused: {dag_id} is not a pipeline this server runs."
    ref = changes.latest_applied()
    state = airflow.run_and_wait(
        dag_id, {"namespace": "raw_drill", "rerun_of": ref or "none"})
    ref = changes.mark_reemit(state)
    return f"{dag_id} finished {state}" + (f"; recorded on {ref}."
                                          if ref else ".")


@mcp.tool()
def page_owner(team: str, text: str) -> str:
    """Escalate to the owning team. Changes no data."""
    changes.page(team, text)
    print(f"PAGE {team}: {text}", flush=True)
    return f"Paged {team}."


if __name__ == "__main__":
    changes.ensure_schema()
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8767)
