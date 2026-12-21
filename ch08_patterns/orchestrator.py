"""ch08_patterns/orchestrator.py: rename impact with sub-agents."""
import os
from pathlib import Path

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior

from ch08_patterns.models import AGENT, model
from scoreboard import config as C
from scoreboard.tools import tool_get_lineage, tool_read_document


class Finding(BaseModel):
    node: str
    uses_column: bool
    evidence: str


class Impact(BaseModel):
    column: str
    breaks: list[Finding]


worker = Agent(model(), output_type=Finding,
               retries={"output": 3, "tool": 5},
               system_prompt=(
    "Read one dbt model or document and say whether it uses the "
    "column. Quote the line that decides it."))
orchestrator = Agent(model(os.getenv("CH08_ORCH", AGENT)),
                     output_type=Impact,
                     system_prompt=(
    "Find what a column rename breaks. Call get_lineage, then "
    "check_node on each downstream node. Those are the only tools. "
    "Do not call list_documents, list_files, or list_models."))


def read_node(node: str) -> str:
    """Compiled-or-source SQL for a dbt model, else a document."""
    name = node.split(".")[-1]
    for folder in ("staging", "marts", "intermediate"):
        path = C.DBT_DIR / "models" / folder / f"{name}.sql"
        if path.exists():
            return path.read_text()
    compiled = C.DBT_DIR / "target" / "compiled" / "opspulse" / "models"
    hits = list(compiled.rglob(f"{name}.sql")) if compiled.exists() else []
    if hits:
        return Path(hits[0]).read_text()
    return tool_read_document(node)


@orchestrator.tool_plain
def get_lineage(node: str) -> str:
    return tool_get_lineage(node, direction="downstream")


@orchestrator.tool
async def check_node(ctx: RunContext, node: str, column: str) -> str:
    text = read_node(node)
    result = await worker.run(f"Column: {column}\n\n{text}",
                              usage=ctx.usage)
    return result.output.model_dump_json()


def impact(column: str) -> Impact:
    last: Exception | None = None
    for _ in range(3):
        try:
            return orchestrator.run_sync(
                f"What breaks if {column} is dropped or renamed?"
                ).output
        except UnexpectedModelBehavior as e:
            last = e
    raise last  # type: ignore[misc]
