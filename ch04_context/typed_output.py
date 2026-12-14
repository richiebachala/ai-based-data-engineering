"""Listings 4-2 and 4-3: a typed answer through Ollama's json_schema.

    .venv/bin/python -m ch04_context.typed_output

This call has no tool, so the model cannot run its query: the value is
its guess. Listing 4-4 (typed_agent.py) gives it run_sql.
"""

from openai import OpenAI
from pydantic import BaseModel, Field

from ch04_context.prompt import opspulse_prompt


class MetricAnswer(BaseModel):
    sql: str = Field(description="The read-only Trino query you ran.")
    value: float = Field(description="The number the query returned.")
    definition: str = Field(
        description="The rule you applied, in one sentence.")
    ambiguity_noted: bool = Field(
        description="True if the question could reasonably mean "
                    "something else.")
    missing_context: list[str] = Field(
        default_factory=list,
        description="Anything you needed and did not have.")


def main() -> None:
    from scoreboard.context import catalog_context
    prompt = opspulse_prompt("How many paying customers do we have?",
                             catalog_context())
    client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

    resp = client.chat.completions.create(
        model="gemma4:12b",
        messages=prompt.messages(),
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "MetricAnswer",
                            "schema": MetricAnswer.model_json_schema()},
        },
    )
    answer = MetricAnswer.model_validate_json(
        resp.choices[0].message.content)
    print(answer.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
