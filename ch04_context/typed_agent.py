"""Listing 4-4: the same answer through PydanticAI, with run_sql as a
tool and a read-only check as the third validation layer.

    .venv/bin/python -m ch04_context.typed_agent
"""

import logging

from pydantic_ai import Agent, ModelRetry, NativeOutput
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider

from ch04_context.prompt import opspulse_prompt
from ch04_context.typed_output import MetricAnswer
from scoreboard.context import catalog_context
from scoreboard.tools import tool_run_sql

log = logging.getLogger("typed_agent")
prompt = opspulse_prompt("How many paying customers do we have?",
                         catalog_context())

model = OpenAIChatModel(
    "gemma4:12b",
    provider=OllamaProvider(base_url="http://localhost:11434/v1"))

agent = Agent(model, output_type=NativeOutput(MetricAnswer),
              system_prompt=prompt.system(), retries={"output": 2})


@agent.tool_plain
def run_sql(query: str) -> str:
    """Run one read-only Trino query on catalog opspulse; returns CSV."""
    return tool_run_sql(query)


@agent.output_validator
def read_only(answer: MetricAnswer) -> MetricAnswer:
    first = answer.sql.lstrip().split(None, 1)[0].upper()
    if first not in ("SELECT", "WITH"):
        log.warning("retry: %s", first)
        raise ModelRetry("Only read-only SELECT queries are allowed.")
    return answer


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    result = agent.run_sync(prompt.user())
    print(result.output)
