"""ch11_self_healing/remediation.py: the one shape a fix may take."""
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Kind = Literal["backfill_partition", "dbt_patch", "page_owner", "none"]
WRITES = {"backfill_partition", "dbt_patch"}


class Remediation(BaseModel):
    incident_id: str
    kind: Kind
    target: str = Field(description="The table or dbt model it changes")
    days: list[str] = Field([], description="ISO days to backfill")
    patch: str | None = Field(None, description="Unified diff, dbt only")
    evidence: str = Field(description="The query result that decided it")
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def complete(self) -> "Remediation":
        if self.kind == "backfill_partition" and not self.days:
            raise ValueError('kind "backfill_partition" needs the field '
                             '"days": a list such as ["2026-06-29"]')
        if self.kind == "dbt_patch" and not self.patch:
            raise ValueError('kind "dbt_patch" needs the field "patch": '
                             'a unified diff')
        if self.kind in WRITES and self.confidence < 0.7:
            self.kind = "page_owner"     # unsure fixes go to a person
        return self


class Outcome(BaseModel):
    ref: str | None = Field(description="The change request, if any")
    action: Literal["fixed", "paged", "left_alone"]
    symptom: str = Field(description="The failed check, in one line")
    summary: str
