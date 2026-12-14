"""Listing 4-1: a prompt as a spec (Persona, Task, Context, Format).

    .venv/bin/python -m ch04_context.prompt   # print an OpsPulse prompt
"""

from dataclasses import dataclass
import json

FALLBACK = (
    "If the context is not enough to answer correctly, say what is "
    "missing instead of answering."
)


@dataclass
class DataPrompt:
    persona: str
    task: str
    context: dict          # serialized as JSON in the user message
    output_format: str
    fallback: str = FALLBACK

    def system(self) -> str:
        return f"{self.persona}\n\n{self.fallback}"

    def user(self) -> str:
        return (f"Task: {self.task}\n\n"
                f"Context:\n{json.dumps(self.context, indent=2)}\n\n"
                f"Output format: {self.output_format}")

    def messages(self) -> list[dict]:
        return [{"role": "system", "content": self.system()},
                {"role": "user", "content": self.user()}]


def opspulse_prompt(question: str, catalog: str) -> DataPrompt:
    """The OpsPulse examples from Table 4-1, with the catalog as context."""
    return DataPrompt(
        persona="You are the OpsPulse data agent. You write Trino SQL, "
        "read-only, against the listed tables only. Today is 2026-06-30.",
        task=f"Answer the question with a query you have run. Never "
        f"guess a number. Question: {question}",
        context={"catalog": catalog},
        output_format="One JSON object with sql, value, definition, "
        "ambiguity_noted and missing_context.",
    )


if __name__ == "__main__":
    from scoreboard.context import catalog_context
    p = opspulse_prompt("How many paying customers do we have?",
                        catalog_context())
    for m in p.messages():
        print(f"--- {m['role']}\n{m['content'][:600]}")
