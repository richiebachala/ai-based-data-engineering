"""ch11_self_healing/airflow.py: trigger a DAG run and wait for it.

The compose file runs Airflow with SIMPLE_AUTH_MANAGER_ALL_ADMINS, so
the REST API on :8088 takes requests without a token on the laptop.
"""
import os
import time

import httpx

API = os.environ.get("OPSPULSE_AIRFLOW_API", "http://localhost:8088/api/v2")
DAGS = {"opspulse_iot_daily"}
DONE = {"success", "failed"}


def trigger(dag_id: str, conf: dict) -> str:
    r = httpx.post(f"{API}/dags/{dag_id}/dagRuns", timeout=30,
                   json={"logical_date": None, "conf": conf})
    r.raise_for_status()
    return r.json()["dag_run_id"]


def state(dag_id: str, run_id: str) -> str:
    r = httpx.get(f"{API}/dags/{dag_id}/dagRuns/{run_id}", timeout=30)
    r.raise_for_status()
    return r.json()["state"]


def wait(dag_id: str, run_id: str, limit_s: int = 1800) -> str:
    end = time.monotonic() + limit_s
    while time.monotonic() < end:
        try:
            s = state(dag_id, run_id)
        except httpx.TransportError:   # the API server restarts a worker
            s = None
        if s in DONE:
            return s
        time.sleep(5)
    return "timed_out"


def run_and_wait(dag_id: str, conf: dict) -> str:
    return wait(dag_id, trigger(dag_id, conf))


def task_states(dag_id: str, run_id: str) -> dict[str, tuple[str, int]]:
    """task_id -> (state, try_number) for one run."""
    r = httpx.get(f"{API}/dags/{dag_id}/dagRuns/{run_id}/taskInstances",
                  timeout=30)
    r.raise_for_status()
    return {t["task_id"]: (t["state"], t["try_number"])
            for t in r.json()["task_instances"]}
