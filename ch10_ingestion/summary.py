"""ch10_ingestion/summary.py: a readable profile summary."""
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider

model = OpenAIChatModel(
    "gemma4:12b",
    provider=OllamaProvider(base_url="http://localhost:11434/v1"))
agent = Agent(model, system_prompt=(
    "You write data-quality notes for a data owner. Use only the "
    "anomalies given. Three sentences. Name each table, column and "
    "rate exactly as written."))


def summarise(found: list[dict]) -> str:
    return agent.run_sync(f"Anomalies:\n{found}").output
