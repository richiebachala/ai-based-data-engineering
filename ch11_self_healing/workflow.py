"""ch11_self_healing/workflow.py: one durable workflow per incident."""
import os

from dbos import DBOS, DBOSConfig
from pydantic_ai import DeferredToolRequests, DeferredToolResults
from pydantic_ai import ToolDenied
from pydantic_ai.exceptions import UsageLimitExceeded

from ch11_self_healing import changes
from ch11_self_healing.agent import agent
from ch11_self_healing.halt import LIMITS, MAX_ROUNDS, HaltReason, close

PG = "postgresql://opspulse:opspulse@localhost:5432/opspulse"
WAIT_S = int(os.environ.get("OPSPULSE_APPROVAL_WAIT_S", 6 * 3600))


def launch() -> None:
    DBOS(config=DBOSConfig(name="opspulse-remediation",
                           system_database_url=PG,
                           dbos_system_schema="dbos"))
    DBOS.launch()


@DBOS.step()
def notify(incident_id: str, ref: str) -> None:
    changes.await_decision(ref, DBOS.workflow_id)
    print(f"{incident_id}: change request {ref} needs a decision")


async def ask(*args, **kw):
    """One agent run; None when the budget is spent."""
    try:
        return await agent.run(*args, **kw, usage_limits=LIMITS)
    except UsageLimitExceeded:
        return None


@DBOS.workflow()
async def handle_incident(incident_id: str) -> str:
    halt = None
    result = await ask(changes.brief(incident_id))
    for _ in range(MAX_ROUNDS):
        if result is None:
            break
        if not isinstance(result.output, DeferredToolRequests):
            out = result.output
            halt = halt or (HaltReason.PASSED if changes.green(out.ref)
                            else HaltReason.BLOCKED)
            return close(incident_id, out, halt)
        answers = DeferredToolResults()
        for call in result.output.approvals:
            ref = call.args_as_dict()["ref"]
            notify(incident_id, ref)
            msg = await DBOS.recv_async(ref, timeout_seconds=WAIT_S)
            if msg is None:
                halt, msg = HaltReason.TIMED_OUT, {
                    "decision": "denied", "reason": "no decision in time"}
            elif msg["decision"] != "approved":
                halt = HaltReason.DENIED
            answers.approvals[call.tool_call_id] = (
                True if msg["decision"] == "approved"
                else ToolDenied(f"{msg['reason']}. Escalate; change "
                                "nothing."))
        result = await ask(message_history=result.all_messages(),
                           deferred_tool_results=answers)
    return close(incident_id, None, halt or HaltReason.MAX_ITERATIONS)
