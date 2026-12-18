"""ch08_patterns/router.py: alert triage with a typed route."""
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from ch08_patterns.models import model

Kind = Literal["null_rate", "schema_drift", "freshness",
               "volume_drop", "unknown"]


class Route(BaseModel):
    kind: Kind
    confidence: float = Field(ge=0, le=1)
    evidence: str = Field(description="The alert field that decided it")


classifier = Agent(model(), output_type=Route,
                   retries={"output": 2},
                   system_prompt="Classify one data-quality alert.")

FIRST_STEPS = {
    "null_rate": "Compare the null share by device and by day.",
    "schema_drift": "Diff the source columns against the last run.",
    "freshness": "Find the newest event time and the last load time.",
    "volume_drop": "Compare row counts by source for seven days.",
}


def triage(alert: dict) -> dict:
    route = classifier.run_sync(str(alert)).output
    if route.kind == "unknown" or route.confidence < 0.7:
        return {"route": "human", "why": route.evidence}
    return {"route": route.kind, "first_step": FIRST_STEPS[route.kind],
            "why": route.evidence}
