"""ch10_ingestion/ticket_audit.py: the rule against a model."""
from pydantic import BaseModel
from pydantic_ai import Agent, NativeOutput

from ch10_ingestion.summary import model


class Verdict(BaseModel):
    mentions_firmware_rollback: bool
    reason: str


judge = Agent(model, output_type=NativeOutput(Verdict), system_prompt=(
    "Does this support ticket say a firmware update was rolled back "
    "or asks for a firmware rollback? Firmware updates and rollbacks "
    "of other things do not count."))


def audit(sample: list[dict]) -> list[dict]:
    out = []
    for t in sample:
        v = judge.run_sync(t["body"]).output
        out.append({"ticket_id": t["ticket_id"], "rule": t["rule"],
                    "model": v.mentions_firmware_rollback,
                    "reason": v.reason})
    return out
