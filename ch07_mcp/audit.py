"""ch07_mcp/audit.py: one row per tool call in audit.tool_calls."""
import json
import time
import uuid

import psycopg

from ch07_mcp.errors import TypedError
from scoreboard import config as C

DDL = """
CREATE SCHEMA IF NOT EXISTS audit;
CREATE TABLE IF NOT EXISTS audit.tool_calls (
    call_id     uuid PRIMARY KEY,
    called_at   timestamptz NOT NULL DEFAULT now(),
    agent       text NOT NULL,
    tool        text NOT NULL,
    arguments   jsonb NOT NULL,
    outcome     text NOT NULL CHECK (outcome IN ('ok', 'error')),
    error_code  text,
    result_rows integer,
    ms          integer NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.change_requests (
    ref         uuid PRIMARY KEY,
    filed_at    timestamptz NOT NULL DEFAULT now(),
    kind        text NOT NULL,
    payload     jsonb NOT NULL
);"""


def ensure_schema() -> None:
    with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
        pg.execute(DDL)


def audited(agent: str, tool: str, args: dict, call) -> str:
    """Run call(), then log it, whether it returned or raised."""
    start, code, rows = time.monotonic(), None, None
    try:
        out = call()
        if tool == "run_sql":
            rows = max(out.count("\n") - 1, 0)
        return out
    except TypedError as e:
        code = e.code
        raise
    except Exception:
        code = "INTERNAL"
        raise
    finally:
        ms = round(1000 * (time.monotonic() - start))
        with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
            pg.execute(
                "INSERT INTO audit.tool_calls (call_id, agent, tool, "
                "arguments, outcome, error_code, result_rows, ms) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (uuid.uuid4(), agent, tool, json.dumps(args),
                 "error" if code else "ok", code, rows, ms))


def file_request(kind: str, payload: dict) -> str:
    """Record a change request. Nothing is executed."""
    ref = uuid.uuid4()
    with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
        pg.execute(
            "INSERT INTO audit.change_requests (ref, kind, payload) "
            "VALUES (%s, %s, %s)",
            (ref, kind, json.dumps(payload)))
    return str(ref)
