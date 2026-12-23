"""ch10_ingestion/describe.py: propose descriptions and tags."""
from typing import Literal

from pydantic import BaseModel
from pydantic_ai import Agent, NativeOutput

from ch10_ingestion.summary import model


class ColumnDoc(BaseModel):
    name: str
    description: str
    pii: Literal["none", "contact", "financial", "identifier"]


class ModelDoc(BaseModel):
    columns: list[ColumnDoc]


writer = Agent(model, output_type=NativeOutput(ModelDoc), system_prompt=(
    "Describe each column in one sentence for the data catalog. Use "
    "the model SQL and the profile counts only. Tag personal data: "
    "contact (names, email, phone), financial (fees, bank details), "
    "identifier (customer or contract IDs), else none."))


def propose(sql: str, profile: list[dict]) -> ModelDoc:
    counts = [{k: c[k] for k in ("name", "null_pct", "distinct")}
              for c in profile]
    return writer.run_sync(f"SQL:\n{sql}\n\nProfile:\n{counts}").output
