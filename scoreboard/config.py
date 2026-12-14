"""Scoreboard settings: caps and endpoints, overridable by environment.

Every value has an SB_* variable, so CI and the Makefile can change a
cap without touching code. The run CLI (run.py) adds flags on top.
"""

from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).parent
CODE = HERE.parent
RESULTS = HERE / "results"
DEFAULT_QUESTIONS = HERE / "questions_v2.yaml"


def _env(name: str, default, cast=str):
    raw = os.getenv(name)
    return default if raw in (None, "") else cast(raw)


# Caps. Hitting one ends the episode and records why (stopped=...).
MAX_TURNS = _env("SB_MAX_TURNS", 10, int)
MAX_OUTPUT_TOKENS = _env("SB_MAX_OUTPUT_TOKENS", 4096, int)
REQUEST_TIMEOUT = _env("SB_REQUEST_TIMEOUT", 300, int)   # s per model call
EPISODE_BUDGET = _env("SB_EPISODE_BUDGET", 600, int)     # s per question
TRINO_TIMEOUT = _env("SB_TRINO_TIMEOUT", "60s")          # per query
MAX_TOOL_CHARS = _env("SB_MAX_TOOL_CHARS", 4000, int)

# Platform endpoints.
TRINO_HOST = _env("SB_TRINO_HOST", "localhost")
TRINO_PORT = _env("SB_TRINO_PORT", 8080, int)
TRINO_USER = _env("SB_TRINO_USER", "agent")
TRINO_CATALOG = _env("SB_TRINO_CATALOG", "opspulse")
DBT_DIR = Path(_env("SB_DBT_DIR", CODE / "opspulse_dbt", Path))
MF = Path(_env("SB_MF", CODE / ".venv-dbt" / "bin" / "mf", Path))
PG_DSN = _env("SB_PG_DSN", "postgresql://opspulse:opspulse@localhost:5432/"
              "opspulse")
# Context rot (Chapter 4): tokens of irrelevant catalog text added to the
# ch04+ context. Run one tag per size.
CONTEXT_PADDING = _env("SB_CONTEXT_PADDING", 0, int)

# Model endpoint: any OpenAI-compatible server.
BASE_URL = _env("SB_BASE_URL", "http://localhost:11434/v1")
API_KEY = _env("SB_API_KEY", "ollama")
MODELS = _env("SB_MODELS", "gemma4:12b").split()
ARMS = _env("SB_ARMS", "baseline semantic").split()
RUNS = _env("SB_RUNS", 3, int)
QUESTIONS = Path(_env("SB_QUESTIONS", DEFAULT_QUESTIONS, Path))
