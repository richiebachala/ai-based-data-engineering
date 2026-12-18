"""ch08_patterns/models.py: the agent model, the judge and usage."""
import os

from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.usage import RunUsage

from scoreboard import config as C

AGENT = os.getenv("CH08_AGENT", C.MODELS[0])     # gemma4:12b
JUDGE = os.getenv("CH08_JUDGE", "gpt-oss:20b")


def model(name: str = AGENT) -> OpenAIChatModel:
    return OpenAIChatModel(name,
                           provider=OllamaProvider(base_url=C.BASE_URL))


def tokens(usage: RunUsage) -> int:
    return usage.input_tokens + usage.output_tokens
