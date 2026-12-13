"""OpenLineage HTTP receiver: one row per run event in lineage.events.

Airflow's OpenLineage provider POSTs RunEvent JSON to /api/v1/lineage.
We keep the raw event as jsonb and lift the fields people filter on.
Standard library HTTP server plus psycopg; no framework.
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg

DSN = os.environ.get(
    "DATABASE_URL", "postgresql://opspulse:opspulse@postgres/opspulse"
)

DDL = """
CREATE SCHEMA IF NOT EXISTS lineage;
CREATE TABLE IF NOT EXISTS lineage.events (
    id            bigserial PRIMARY KEY,
    received_at   timestamptz NOT NULL DEFAULT now(),
    event_time    timestamptz,
    event_type    text,
    job_namespace text,
    job_name      text,
    run_id        text,
    inputs        text[],
    outputs       text[],
    payload       jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS events_run_idx ON lineage.events (run_id);
CREATE INDEX IF NOT EXISTS events_job_idx
    ON lineage.events (job_namespace, job_name);
"""

INSERT = """
INSERT INTO lineage.events (event_time, event_type, job_namespace,
    job_name, run_id, inputs, outputs, payload)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


def names(datasets):
    return [f"{d.get('namespace')}/{d.get('name')}" for d in datasets or []]


def row(ev):
    job, run = ev.get("job") or {}, ev.get("run") or {}
    return (
        ev.get("eventTime"), ev.get("eventType"), job.get("namespace"),
        job.get("name"), run.get("runId"), names(ev.get("inputs")),
        names(ev.get("outputs")), json.dumps(ev),
    )


def connect():
    for attempt in range(30):
        try:
            conn = psycopg.connect(DSN, autocommit=True)
            conn.execute(DDL)
            return conn
        except psycopg.OperationalError:
            time.sleep(2)
    raise SystemExit("postgres not reachable")


CONN = connect()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            CONN.execute(INSERT, row(json.loads(body)))
            self.send_response(201)
        except (ValueError, psycopg.Error) as exc:
            print("rejected event:", exc, flush=True)
            self.send_response(400)
        self.end_headers()

    def do_GET(self):  # health check
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 5000), Handler).serve_forever()
