"""ch08_patterns/budget.py: a hard budget, a partial answer."""
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.usage import UsageLimits

from ch07_mcp.agent import make_agent

LIMITS = UsageLimits(request_limit=10, tool_calls_limit=8,
                     total_tokens_limit=60_000)


async def ask(system: str, question: str,
              limits: UsageLimits | None = None) -> dict:
    agent = make_agent(system)
    try:
        result = await agent.run(question,
                                 usage_limits=limits or LIMITS)
        return {"answer": result.output, "stopped": None}
    except UsageLimitExceeded as e:
        return {"answer": None, "stopped": "budget", "why": str(e)}
