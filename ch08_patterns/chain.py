"""ch08_patterns/chain.py: a column description in three steps."""
import json

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from ch08_patterns.models import model
from scoreboard.context import catalog_row
from scoreboard.tools import sql_rows


class Draft(BaseModel):
    description: str = Field(description="One or two plain sentences")
    claims: list[str] = Field(description="Each fact the description "
                              "states about the values")


class Findings(BaseModel):
    contradicted: list[str] = Field(
        description="Claims the samples or profile contradict")


drafter = Agent(model(), output_type=Draft, system_prompt=(
    "Describe one warehouse column for an analyst. Use only the "
    "catalog entry and the sample values you are given."))
checker = Agent(model(), output_type=Findings, retries={"output": 2},
                system_prompt=(
    "Return every claim that the sample values or the column profile "
    "contradict. A column with nulls must say so; treat a draft that "
    "calls the column complete, or that never mentions nulls when the "
    "profile has any, as a contradiction. Return an empty list if "
    "none do."))


def profile(table: str, column: str) -> str:
    _, [(n, nulls, distinct)] = sql_rows(
        f"select count(*), count(*) - count({column}), "
        f"count(distinct {column}) from {table}")
    return f"{n} rows, {nulls} null, {distinct} distinct"


def describe(model_name: str, column: str) -> str:
    table = f"staging.{model_name}"
    _, rows = sql_rows(f"select {column} from {table} "
                       f"where {column} is not null limit 20")
    samples = [r[0] for r in rows]
    entry = catalog_row(model_name, column)
    draft = drafter.run_sync(f"{entry}\nSample values: {samples}").output
    if len(draft.description) < 20:                       # gate 1
        raise ValueError(f"{model_name}.{column}: empty draft")
    wrong = checker.run_sync(f"Claims: {draft.claims}\nSample values: "
                             f"{samples}\nProfile: "
                             f"{profile(table, column)}").output.contradicted
    if wrong:                                             # gate 2
        raise ValueError(f"{model_name}.{column}: {wrong}")
    return (f"      - name: {column}\n"                   # step 3
            f"        description: {json.dumps(draft.description)}\n")
