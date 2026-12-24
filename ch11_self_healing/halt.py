"""ch11_self_healing/halt.py: how an incident ends, what is kept."""
from enum import Enum

import psycopg
from dbos import DBOS
from pydantic_ai.usage import UsageLimits

from ch04_context.memory import remember
from scoreboard import config as C

LIMITS = UsageLimits(request_limit=24, tool_calls_limit=20,
                     total_tokens_limit=160_000)
MAX_ROUNDS = 2                       # approval rounds per incident


class HaltReason(str, Enum):
    PASSED = "passed"                # re-emitted, checks green
    MAX_ITERATIONS = "max_iterations"
    BLOCKED = "blocked"              # nothing the agent may do fixes it
    DENIED = "denied"
    TIMED_OUT = "timed_out"


@DBOS.step()
def close(incident_id: str, out, halt: HaltReason) -> str:
    with psycopg.connect(C.PG_DSN, autocommit=True) as pg:
        pg.execute(
            "UPDATE audit.incidents SET halt = %s, closed_at = now(), "
            "summary = %s WHERE incident_id = %s",
            (halt.value, out.summary if out else None, incident_id))
        if halt is HaltReason.PASSED:
            remember(pg, out.symptom, out.action, out.summary,
                     outcome="confirmed")
    return halt.value
