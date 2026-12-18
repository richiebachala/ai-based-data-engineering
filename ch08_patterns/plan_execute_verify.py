"""ch08_patterns/plan_execute_verify.py: a typed plan, checked steps."""
from pydantic import AliasChoices, BaseModel, Field
from pydantic_ai import Agent

from ch07_mcp.data import raw_tables
from ch07_mcp.guard import check_sql
from ch08_patterns.models import model
from scoreboard.tools import sql_rows


class Step(BaseModel):
    purpose: str = Field(validation_alias=AliasChoices(
        "purpose", "description"))
    sql: str
    expect_columns: list[str] = Field(default_factory=list)
    min_rows: int = Field(1, ge=0)


planner = Agent(model(), output_type=list[Step], retries={"output": 3},
                system_prompt=(
    "Plan read-only Trino queries over the OpsPulse raw tables "
    "(catalog opspulse, schema raw) that answer the question. One "
    "SELECT per step; later steps may use earlier results. The "
    "Chapter 7 guard refuses anything but one SELECT on schema raw. "
    "Each step has purpose, sql, expect_columns, min_rows — not "
    "description. Trino has no countif; use count(*) FILTER "
    "(WHERE ...) or SUM(CASE WHEN ... THEN 1 ELSE 0 END). Compare "
    "dates with DATE literals."))


def verify(step: Step, cols: list[str], rows: list) -> str | None:
    missing = set(step.expect_columns) - set(cols)
    if missing:
        return f"missing columns {sorted(missing)}"
    if len(rows) < step.min_rows:
        return f"{len(rows)} rows, expected at least {step.min_rows}"
    return None


def run(question: str) -> list[dict]:
    plan = planner.run_sync(question).output
    done = []
    tables = raw_tables()
    for step in plan:
        check_sql(step.sql, tables)           # Chapter 7 guard raises
        try:
            cols, rows = sql_rows(step.sql)
        except Exception as e:
            problem = str(e)[:300]
            cols, rows = [], []
        else:
            problem = verify(step, cols, rows)
        if problem:
            fix = planner.run_sync(
                f"{question}\nStep '{step.purpose}' failed: {problem}. "
                f"Done so far: {done}. Replan the remaining steps.")
            return done + [{"failed": step.purpose, "replan": fix.output}]
        done.append({"step": step.purpose, "rows": rows[:5]})
    return done
