"""ch11_self_healing/watch.py: failed Airflow runs become incidents.
Polls the REST API and starts one DBOS workflow per failed run."""
import json
import time

import httpx
import psycopg
from dbos import DBOS, SetWorkflowID

from ch11_self_healing.workflow import handle_incident, launch
from scoreboard import config as C

API = "http://localhost:8088/api/v2/dags/opspulse_iot_daily/dagRuns"


def failed(client: httpx.Client, url: str, key: str) -> list[dict]:
    r = client.get(url, params={"state": "failed"})
    r.raise_for_status()
    return r.json()[key]


def open_incident(run: dict, tasks: list[str]) -> None:
    wid = f"opspulse_iot_daily:{run['dag_run_id']}"
    with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
        pg.execute(
            "INSERT INTO audit.incidents (incident_id, failed_tasks, "
            "params) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (wid, tasks, json.dumps(run["conf"] or {})))
    with SetWorkflowID(wid):
        DBOS.start_workflow(handle_incident, wid)


if __name__ == "__main__":
    launch()
    with httpx.Client(timeout=10) as client:
        while True:
            for run in failed(client, API, "dag_runs"):
                if (run["conf"] or {}).get("rerun_of"):
                    continue    # a re-emit belongs to its incident
                ti = f"{API}/{run['dag_run_id']}/taskInstances"
                tasks = [t["task_id"]
                         for t in failed(client, ti, "task_instances")]
                open_incident(run, tasks)
            time.sleep(30)
