"""ch11_self_healing/agent.py: the remediation agent."""
import os

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.capabilities import LocalWorkspace
from pydantic_ai.durable_exec.dbos import DBOSDurability
from pydantic_ai.mcp import MCPToolset
from pydantic_ai_harness import Skills

from ch08_patterns.models import model
from ch11_self_healing.remediation import Outcome

DATA = os.environ.get("OPSPULSE_MCP_URL", "http://127.0.0.1:8765/mcp")
OPS = os.environ.get("OPSPULSE_OPS_URL", "http://127.0.0.1:8767/mcp")
NEEDS_APPROVAL = {"apply_change", "rollback_change"}

data = MCPToolset(DATA, id="opspulse-data", tool_error_behavior="failed")
ops = MCPToolset(OPS, id="opspulse-ops", tool_error_behavior="failed",
                 read_timeout=1200)     # rerun_dag waits out retries

agent = Agent(
    model(),
    name="opspulse-remediator",
    instructions="You handle one OpsPulse pipeline incident. Use the "
    "incident runbook Skill. File a fix, or page the owner.",
    toolsets=[data, ops.approval_required(
        lambda ctx, tool, args: tool.name in NEEDS_APPROVAL)],
    output_type=[Outcome, DeferredToolRequests],
    capabilities=[DBOSDurability(), LocalWorkspace("."),
                  Skills(".agents/skills")],
)
