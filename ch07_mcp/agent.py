"""ch07_mcp/agent.py: the scoreboard agent on PydanticAI + MCP."""
from __future__ import annotations

import asyncio
import os
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ToolOutput
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import RunUsage, UsageLimits

from ch12_ops.wrap_episode import tokens_from
from scoreboard import config as C
from scoreboard.agent import ARMS, SYSTEM, context_for
from scoreboard.tools import table_listing

MCP_URL = os.environ.get("OPSPULSE_MCP_URL", "http://127.0.0.1:8765/mcp")


class Answer(BaseModel):
    answer_type: Literal["number", "text", "list", "clarify", "refuse"]
    value: float | None = Field(None, description="The number, for "
                                "answer_type number")
    text: str | None = Field(None, description="The text answer, your "
                             "clarifying question, or the reason you "
                             "refuse")
    items: list[str] | None = Field(None, description="The members, "
                                    "for answer_type list")
    ambiguity_noted: bool = Field(description="True if the question "
                                  "could reasonably mean something else")
    definition: str = Field(description="The rule you applied, in one "
                            "sentence")


def make_agent(system: str, url: str = MCP_URL,
               model_name: str | None = None):
    model = OpenAIChatModel(
        model_name or C.MODELS[0],
        provider=OllamaProvider(base_url=C.BASE_URL))
    return Agent(
        model, system_prompt=system,
        toolsets=[MCPToolset(url, tool_error_behavior="failed")],
        output_type=ToolOutput(Answer, name="submit_answer",
                               description="Submit your final answer. "
                               "Call exactly once."),
        model_settings=ModelSettings(max_tokens=C.MAX_OUTPUT_TOKENS,
                                     timeout=C.REQUEST_TIMEOUT))


def system_for(arm: str, tables: str | None = None) -> str:
    cfg = ARMS[arm]
    tables = context_for(cfg.get("context"), C.CONTEXT_PADDING) \
        or tables or table_listing()
    return SYSTEM.format(arm=cfg["text"], tables=tables)


def trajectory_from(messages) -> list[dict]:
    """Map PydanticAI all_messages() into the scoreboard trajectory."""
    traj, pending = [], {}
    for m in messages:
        for p in getattr(m, "parts", []) or []:
            name = type(p).__name__
            if "ToolCall" in name and hasattr(p, "tool_name"):
                args = p.args
                if isinstance(args, str):
                    import json
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        pass
                pending[getattr(p, "tool_call_id", id(p))] = {
                    "tool": p.tool_name, "args": args}
            elif "ToolReturn" in name:
                key = getattr(p, "tool_call_id", None)
                rec = pending.pop(key, {
                    "tool": getattr(p, "tool_name", "?"), "args": None})
                content = getattr(p, "content", "")
                rec["result"] = str(content)[:300]
                traj.append(rec)
    return traj


async def run_episode(agent: Agent, question: str,
                      usage: RunUsage | None = None):
    async with asyncio.timeout(C.EPISODE_BUDGET):
        result = await agent.run(
            question, usage=usage,
            usage_limits=UsageLimits(request_limit=C.MAX_TURNS))
    return result


def run_scoreboard_episode(model: str, arm: str, question: str,
                           tables: str) -> dict:
    """Same dict shape as scoreboard.agent.run_episode."""
    import time
    start = time.monotonic()
    system = system_for(arm, tables)
    agent = make_agent(system, model_name=model)
    spent = RunUsage()  # filled as the run goes, kept if it stops early
    try:
        result = asyncio.run(run_episode(agent, question, spent))
        out = result.output
        msgs = result.all_messages()
        answer = out.model_dump() if hasattr(out, "model_dump") else out
        traj = [t for t in trajectory_from(msgs)
                if t.get("tool") != "submit_answer"]
        traj.append({"tool": "submit_answer", "args": answer})
        prompt, completion = tokens_from(result)
        usage = {"prompt": prompt, "completion": completion}
        return {"answer": answer, "trajectory": traj, "usage": usage,
                "nudges": 0, "nudged": [], "server_retries": 0,
                "seconds": time.monotonic() - start}
    except TimeoutError:
        stopped = {"stopped": "budget"}
    except UsageLimitExceeded:
        stopped = {"stopped": "max_turns"}
    except Exception as e:  # recorded with what it spent
        stopped = {"stopped": "error", "error": str(e)[:500]}
    return {"answer": None, "trajectory": [],
            "usage": {"prompt": spent.input_tokens,
                      "completion": spent.output_tokens},
            "nudges": 0, "seconds": time.monotonic() - start, **stopped}
