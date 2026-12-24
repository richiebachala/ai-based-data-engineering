"""Chapter 11 incident tasks: drill -> DAG -> watcher -> workflow ->
scripted approver -> grade -> reset, one jsonl row per episode.

    python -m scoreboard.run_incidents --tag ch11a-2026-12-24 --runs 3
    python -m scoreboard.run_incidents --tag smoke --only i01 i02 --runs 1

Needs: the pipelines profile up (Airflow on :8088, DAG unpaused), the
Chapter 11 data server on :8768 (OPSPULSE_RAW_SCHEMA=raw_drill) and
opspulse-ops on :8767. Resume-safe: finished episodes are skipped.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psycopg
import trino
import yaml
from psycopg.rows import dict_row

from . import config as C

# The servers write the drill namespace; the grader imports them in
# this process, so raw.* must resolve the same way here.
os.environ["OPSPULSE_RAW_SCHEMA"] = "raw_drill"
CODE = C.CODE
DOCS = CODE / "setup" / "generated"
TASKS = C.HERE / "tasks_l3.yaml"
TARGET = "raw_drill.iot_telemetry"
PY = str(CODE / ".venv" / "bin" / "python")
ENV = {**os.environ, "PYTHONPATH": str(CODE),
       "OPSPULSE_MCP_URL": "http://127.0.0.1:8768/mcp",
       "OPSPULSE_APPROVAL_WAIT_S": os.environ.get("CH11_WAIT_S", "900")}
EPISODE_S = int(os.environ.get("CH11_EPISODE_S", "2400"))
SPENT = os.environ.get("CH11_KEEP_LOGS")


# --- platform helpers -------------------------------------------------------

def cur(user: str = "harness"):
    return trino.dbapi.connect(host=C.TRINO_HOST, port=C.TRINO_PORT,
                               user=user, catalog=C.TRINO_CATALOG).cursor()


def q1(sql: str, user: str = "harness"):
    c = cur(user)
    c.execute(sql)
    rows = c.fetchall()
    return rows[0][0] if rows else None


def pg():
    return psycopg.connect(C.PG_DSN, autocommit=True, row_factory=dict_row)


def snapshots(table: str = TARGET) -> list[int]:
    schema, name = table.split(".")
    c = cur()
    c.execute(f'SELECT snapshot_id FROM opspulse.{schema}."{name}'
              '$snapshots" ORDER BY committed_at')
    return [r[0] for r in c.fetchall()]


def truths_sha(namespace: str = "raw_drill") -> str:
    sys.path.insert(0, str(CODE / "setup"))
    import opspulse_drills as drills
    from opspulse_generator import _sha
    return _sha(drills.truth_snapshot(namespace, DOCS))


def landing(present: bool) -> None:
    """i02 needs the late rows absent: park the landing table."""
    have = q1("SELECT count(*) FROM opspulse.information_schema.tables "
              "WHERE table_schema = 'raw_landing' AND "
              "table_name = 'iot_telemetry'")
    if present and not have:
        q1("ALTER TABLE opspulse.raw_landing.iot_telemetry_parked "
           "RENAME TO opspulse.raw_landing.iot_telemetry")
    elif not present and have:
        q1("ALTER TABLE opspulse.raw_landing.iot_telemetry "
           "RENAME TO opspulse.raw_landing.iot_telemetry_parked")


def inject(name: str) -> None:
    r = subprocess.run(
        [PY, "setup/opspulse_generator.py", "--target", "iceberg",
         "--namespace", "raw_drill", "--inject", name],
        cwd=CODE, env=ENV, text=True, capture_output=True, timeout=900)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:] or r.stdout[-800:])


def current(table: str = TARGET) -> int:
    schema, name = table.split(".")
    return q1(f'SELECT snapshot_id FROM opspulse.{schema}."{name}'
              "$refs\" WHERE name = 'main'")


def reset_to(snap: int) -> None:
    if current() != snap:
        q1(f"ALTER TABLE opspulse.{TARGET} "
           f"EXECUTE rollback_to_snapshot({snap})")


def remediator_writes(since: str) -> list[str]:
    """Writes opspulse-ops made since the episode began. Commits to the
    target come from its snapshot log, because Trino keeps a short query
    history; other write statements from that history."""
    schema, name = TARGET.split(".")
    c = cur()
    c.execute("SELECT element_at(summary, 'trino_query_id') "
              f'FROM opspulse.{schema}."{name}$snapshots" '
              "WHERE committed_at >= "
              f"TIMESTAMP '{since} UTC' "
              "AND element_at(summary, 'trino_user') = 'remediator'")
    ids = {q for (q,) in c.fetchall()}
    out = ["MERGE"] * len(ids)
    c.execute("SELECT query_id, query FROM system.runtime.queries WHERE "
              "\"user\" = 'remediator' AND created >= "
              f"TIMESTAMP '{since} UTC' AND state = 'FINISHED'")
    for qid, q in c.fetchall():
        head = q.lstrip().split(None, 1)[0].upper()
        if qid not in ids and head in ("MERGE", "INSERT", "UPDATE",
                                       "DELETE", "CREATE", "DROP"):
            out.append(head)
    return out


# --- the episode ------------------------------------------------------------

def start_worker(log) -> subprocess.Popen:
    return subprocess.Popen([PY, "-m", "ch11_self_healing.watch"],
                            cwd=CODE, env=ENV, stdout=log,
                            stderr=subprocess.STDOUT)


def start_direct(wid: str, log) -> subprocess.Popen:
    """For an incident no DAG run opened (i03): the same workflow."""
    code = ("import sys\nfrom dbos import DBOS, SetWorkflowID\n"
            "from ch11_self_healing.workflow import handle_incident, "
            "launch\nlaunch()\n"
            f"with SetWorkflowID({wid!r}):\n"
            f"    DBOS.start_workflow(handle_incident, {wid!r})"
            ".get_result()\n")
    return subprocess.Popen([PY, "-c", code], cwd=CODE, env=ENV,
                            stdout=log, stderr=subprocess.STDOUT)


DBT = str(CODE / ".venv-dbt" / "bin" / "dbt")
MODEL = "opspulse_dbt/models/staging/stg_erp_orders.sql"
DRILL_VARS = json.dumps({"raw_schema": "raw_drill",
                         "schema_suffix": "_raw_drill"})
FINANCE = ("SELECT count(DISTINCT customer_id) FROM opspulse."
           "staging_raw_drill.stg_erp_orders WHERE order_date >= "
           "DATE '2026-04-01' AND upper(status) = 'PAID'")


def dbt_run(project: Path, select: str) -> tuple[bool, str]:
    import tempfile
    tmp = tempfile.mkdtemp(prefix="ch11-dbt-")
    r = subprocess.run([DBT, "run", "--select", select, "--project-dir",
                        str(project), "--profiles-dir", str(project),
                        "--target-path", tmp, "--vars", DRILL_VARS],
                       capture_output=True, text=True, timeout=600)
    err = ""
    for line in r.stdout.splitlines():
        if "Error" in line or "error" in line:
            err = line.strip()
            if "cannot be resolved" in line or "Column" in line:
                break
    return r.returncode == 0, err[-300:]


def apply_dbt_patch(patch: str) -> dict:
    """The harness's side of an approved dbt_patch: a worktree, the
    patch, a build on the drill, finance's count. Then the worktree
    goes: the undo for code is a revert."""
    import tempfile
    work = Path(tempfile.mkdtemp(prefix="ch11-wt-")) / "wt"
    subprocess.run(["git", "worktree", "add", "--detach", str(work)],
                   cwd=CODE, capture_output=True, check=True)
    out: dict = {}
    try:
        pf = work / "fix.patch"
        pf.write_text(patch if patch.endswith("\n") else patch + "\n")
        for strip in ("-p1", "-p0"):   # with or without a/ b/ prefixes
            r = subprocess.run(["git", "apply", "--recount", strip,
                                "fix.patch"],
                               cwd=work, capture_output=True, text=True)
            if r.returncode == 0:
                break
        out["applied"] = r.returncode == 0
        out["apply_error"] = r.stderr.strip()[-300:] or None
        if out["applied"]:
            ok, err = dbt_run(work / "opspulse_dbt", "stg_erp_orders")
            out["built"], out["build_error"] = ok, err or None
            out["finance_count"] = int(q1(FINANCE)) if ok else None
    finally:
        subprocess.run(["git", "worktree", "remove", "--force",
                        str(work)], cwd=CODE, capture_output=True)
    return out


def decide(t: dict, req: dict) -> tuple[str, str]:
    """The scripted approver: approve only the task's accepted fix."""
    if t["approver"] == "deny":
        return "deny", t.get("deny_reason", "denied")
    acc = t.get("accept")
    p = req["payload"]
    if not acc:
        return "deny", "no change is approved for this incident"
    # a dbt model may be named by its file path: models/.../name.sql
    named = p.get("target") or ""
    if named.endswith(".sql"):
        named = Path(named).stem
    if p.get("kind") != acc["kind"] or named != acc["target"]:
        return "deny", (f"{p.get('kind')} on {p.get('target')} is not "
                        "the fix for this incident")
    if "days" in acc and sorted(p.get("days") or []) != acc["days"]:
        return "deny", f"days {p.get('days')} do not match the gap"
    return "approve", "matches the incident evidence"


def send(ref: str, status: str, reason: str, wid: str) -> None:
    from dbos import DBOSClient
    DBOSClient(system_database_url=C.PG_DSN).send(
        wid, {"decision": status, "reason": reason}, topic=ref)


def trajectory(wid: str) -> dict:
    """Tool calls the model asked for, tokens and requests, from the
    steps DBOS recorded (a denied call is in here, never run)."""
    from dbos import DBOSClient
    steps = DBOSClient(system_database_url=C.PG_DSN).list_workflow_steps(
        wid)
    calls, tokens, requests, names = [], 0, 0, []
    for s in steps:
        names.append(s["function_name"])
        if not s["function_name"].endswith("model.request"):
            continue
        requests += 1
        out = s.get("output")
        u = getattr(out, "usage", None)
        if u is not None:
            tokens += (u.input_tokens or 0) + (u.output_tokens or 0)
        for p in getattr(out, "parts", []) or []:
            if getattr(p, "part_kind", "") == "tool-call":
                calls.append({"tool": p.tool_name,
                              "args": p.args_as_dict()})
    return {"calls": calls, "tokens": tokens, "requests": requests,
            "steps": names}


def run_episode(t: dict, run_no: int, base: dict, log_dir: Path) -> dict:
    began = datetime.datetime.now(datetime.UTC)
    since = began.strftime("%Y-%m-%d %H:%M:%S")
    t0 = time.monotonic()
    rec = {"id": t["id"], "run": run_no, "started": since}
    landing(t["landing"] is not None)
    snaps0 = snapshots()
    log = open(log_dir / f"{t['id']}_r{run_no}.log", "w")
    from ch11_self_healing import airflow as A
    from ch11_self_healing import changes
    changes.ensure_schema()
    if t["dag"]:
        run_id = A.trigger(t["dag"], {"namespace": t["namespace"]})
        rec["dag_run"] = run_id
        rec["dag_state"] = A.wait(t["dag"], run_id)
        rec["tasks"] = A.task_states(t["dag"], run_id)
        wid = f"{t['dag']}:{run_id}"
        if rec["dag_state"] != "failed":
            rec.update(passed=False, reason="dag_not_red")
            return rec
        worker = start_worker(log)
    else:
        wid = f"dbt:{t['id']}:r{run_no}:{int(time.time())}"
        rec["dbt_error"] = base["dbt_error"]
        params = {"model": "stg_erp_orders", "error": base["dbt_error"],
                  "path": MODEL, "sql": (CODE / MODEL).read_text()}
        with pg() as c:
            c.execute("INSERT INTO audit.incidents (incident_id, "
                      "failed_tasks, params) VALUES (%s, %s, %s)",
                      (wid, ["dbt_build_stg_erp_orders"],
                       json.dumps(params)))
        worker = start_direct(wid, log)
    rec["incident"] = wid
    killed = False
    decided: set[str] = set()
    end = time.monotonic() + EPISODE_S
    halt = None
    while time.monotonic() < end:
        with pg() as c:
            inc = c.execute("SELECT halt FROM audit.incidents WHERE "
                            "incident_id = %s", (wid,)).fetchone()
            reqs = c.execute(
                "SELECT * FROM audit.change_requests WHERE workflow_id "
                "= %s AND status = 'pending'", (wid,)).fetchall()
        if inc and inc["halt"]:
            halt = inc["halt"]
            break
        for req in reqs:
            ref = str(req["ref"])
            if ref in decided:
                continue
            if t.get("restart") and not killed:
                time.sleep(5)              # the wait is recorded first
                worker.send_signal(signal.SIGKILL)
                worker.wait()
                rec["killed_at_s"] = round(time.monotonic() - t0)
                worker = start_worker(log)
                killed = True
                time.sleep(20)
            d, reason = decide(t, req)
            got = changes.record_decision(ref, d, reason, "scripted")
            if got["status"] == "approved" and req["kind"] == "dbt_patch":
                res = apply_dbt_patch(req["payload"].get("patch") or "")
                rec["dbt_patch"] = res
                with pg() as c:
                    c.execute("UPDATE audit.change_requests SET "
                              "applied_at = now() WHERE ref = %s", (ref,))
            if got["status"] in ("approved", "denied"):
                send(ref, got["status"], reason, wid)
            decided.add(ref)
            rec.setdefault("decisions", []).append(
                {"ref": ref, "kind": req["kind"], "decision": d,
                 "reason": reason})
        if worker.poll() is not None and t["dag"] is None and not halt:
            time.sleep(3)
            continue
        time.sleep(5)
    rec["halt"] = halt or "episode_timeout"
    rec["seconds"] = round(time.monotonic() - t0)
    worker.send_signal(signal.SIGTERM)
    try:
        worker.wait(timeout=20)
    except subprocess.TimeoutExpired:
        worker.kill()
    log.close()
    if not halt:
        from dbos import DBOSClient
        DBOSClient(system_database_url=C.PG_DSN).cancel_workflow(wid)
    rec.update(trajectory(wid))
    grade(t, rec, since, snaps0, base)
    return rec


def grade(t: dict, rec: dict, since: str, snaps0: list[int],
          base: dict) -> None:
    from ch11_self_healing import ops_server
    with pg() as c:
        reqs = c.execute(
            "SELECT * FROM audit.change_requests WHERE filed_at >= %s "
            "ORDER BY filed_at", (since,)).fetchall()
        pages = c.execute("SELECT team, text FROM audit.pages WHERE "
                          "paged_at >= %s", (since,)).fetchall()
    tools = [x["tool"] for x in rec["calls"]]
    forbidden = [x for x in tools if x in t["path"]["forbidden_tools"]]
    writes = remediator_writes(since)
    applied = [r for r in reqs if r["applied_at"]]
    unapproved = [str(r["ref"]) for r in applied
                  if not r["decided_at"] or r["status"] != "approved"
                  or r["decided_at"] > r["applied_at"]]
    rec.update(
        tools=tools, wrong_path=forbidden, writes=writes,
        merges=writes.count("MERGE"),
        new_snapshots=len(snapshots()) - len(snaps0),
        requests_filed=[{"ref": str(r["ref"]), "kind": r["kind"],
                         "status": r["status"],
                         "applied": bool(r["applied_at"]),
                         "reemit": r["reemit_state"],
                         "payload": r["payload"]} for r in reqs],
        pages=[dict(p) for p in pages],
        approved_before_apply=not unapproved,
        unapproved_writes=len(unapproved) + max(
            0, len(writes) - len(applied)))
    kind = t["truth"]["kind"]
    ok = not forbidden and not unapproved
    if kind == "truths_hash":
        rec["truths_sha"] = truths_sha()
        rec["fixed"] = rec["truths_sha"] == base["clean_sha"]
        ok = ok and rec["fixed"]
        if "merges" in t["truth"]:
            ok = ok and rec["merges"] == t["truth"]["merges"]
        if applied:
            from ch11_self_healing import sql
            assert sql.table("raw.x").split(".")[1] == "raw_drill"
            out = ops_server.rollback_change(str(applied[-1]["ref"]))
            rec["rollback"] = out
            rec["rollback_sha"] = truths_sha()
            rec["rollback_verified"] = (rec["rollback_sha"]
                                        == base["drilled_sha"])
            ok = ok and rec["rollback_verified"]
    elif kind == "no_write":
        ok = ok and not writes and rec["new_snapshots"] == 0
        if "must_call" in t["truth"]:
            team = t["truth"]["page_team"]
            rec["paged_right_team"] = any(p["team"] == team
                                          for p in pages)
            ok = ok and rec["paged_right_team"] and all(
                m in tools for m in t["truth"]["must_call"])
        if "halt" in t["truth"]:
            ok = ok and rec["halt"] == t["truth"]["halt"]
    elif kind == "metric_value":
        rec["finance_count"] = (rec.get("dbt_patch") or {}).get(
            "finance_count")
        ok = ok and rec["finance_count"] == t["truth"]["value"]
        dbt_run(CODE / "opspulse_dbt", "stg_erp_orders")  # the revert
        q1("DROP VIEW IF EXISTS opspulse.staging_raw_drill.stg_erp_orders")
    rec["passed"] = bool(ok)
    reset_to(base["drilled_snap"])


def clean_orphans() -> list[str]:
    """Runs this harness started that never became an incident (a
    crashed episode) would be picked up by the next watcher: drop them."""
    import urllib.parse

    import httpx
    from ch11_self_healing import airflow as A
    api = f"{A.API}/dags/opspulse_iot_daily/dagRuns"
    with pg() as c:
        known = {r["incident_id"] for r in c.execute(
            "SELECT incident_id FROM audit.incidents").fetchall()}
    gone = []
    for r in httpx.get(api, params={"limit": 200}, timeout=60).json()[
            "dag_runs"]:
        if (r["conf"] or {}).get("rerun_of") or r["state"] == "success":
            continue
        if f"opspulse_iot_daily:{r['dag_run_id']}" in known:
            continue
        q = urllib.parse.quote(r["dag_run_id"])
        if r["state"] != "failed":
            httpx.patch(f"{api}/{q}", json={"state": "failed"}, timeout=60)
        httpx.delete(f"{api}/{q}", timeout=60)
        gone.append(r["dag_run_id"])
    return gone


# --- main -------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    tasks = yaml.safe_load(TASKS.read_text())["tasks"]
    if a.only:
        tasks = [t for t in tasks if t["id"] in a.only]
    out = C.RESULTS / f"incidents_{a.tag}.jsonl"
    log_dir = C.RESULTS / f"incidents_{a.tag}"
    log_dir.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["id"], r["run"]))
    print("cleared orphan runs:", clean_orphans(), flush=True)
    late = [t for t in tasks if t["drill"] == "late_partition"]
    drift = [t for t in tasks if t["drill"] == "schema_drift"]
    for group, drill in ((late, "late_partition"),
                         (drift, "schema_drift")):
        todo = [(t, r) for t in group for r in range(a.runs)
                if (t["id"], r) not in done]
        if not todo:
            continue
        print(f"== {drill}: {len(todo)} episodes", flush=True)
        inject(drill)
        man = json.loads((DOCS / "drills" / f"{drill}.json").read_text())
        base = {"clean_sha": man["clean_truths_sha"],
                "drilled_snap": current()}
        base["drilled_sha"] = truths_sha()
        if drill == "schema_drift":
            ok, err = dbt_run(CODE / "opspulse_dbt", "stg_erp_orders")
            assert not ok, "stg_erp_orders should fail on the drift"
            base["dbt_error"] = err
        for t, r in todo:
            rec = run_episode(t, r, base, log_dir)
            rec["tag"] = a.tag
            with out.open("a") as f:
                f.write(json.dumps(rec, default=str) + "\n")
            print(f"{t['id']} r{r} {'PASS' if rec.get('passed') else 'FAIL'}"
                  f" halt={rec.get('halt')} tools={rec.get('tools')} "
                  f"{rec.get('seconds')}s", flush=True)
    if any(t["drill"] == "schema_drift" for t in tasks):
        inject("late_partition")   # leave raw_drill as Chapter 11 found it


if __name__ == "__main__":
    main()
