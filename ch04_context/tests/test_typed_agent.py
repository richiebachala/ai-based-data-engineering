"""Listing 4-4's read-only validator: a planted DELETE is retried once."""
import json
import logging

import pytest

pytest.importorskip("pydantic_ai")
from pydantic_ai.messages import ModelResponse, TextPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

try:
    from ch04_context import typed_agent as ta
except Exception as e:  # catalog_context() needs the platform's Postgres
    pytest.skip(f"platform not up: {e}", allow_module_level=True)

ANSWERS = [
    {"sql": "DELETE FROM raw.erp_orders", "value": 0},
    {"sql": "SELECT count(DISTINCT customer_id) FROM raw.erp_orders "
            "WHERE status = 'PAID' AND order_date >= DATE '2026-04-01'",
     "value": 8319},
]


def planted(messages, info):
    n = sum(isinstance(m, ModelResponse) for m in messages)
    a = {**ANSWERS[min(n, 1)], "definition": "Finance: a PAID order in the "
         "last 90 days.", "ambiguity_noted": True, "missing_context": []}
    return ModelResponse(parts=[TextPart(json.dumps(a))])


def test_delete_is_retried_once(caplog):
    with caplog.at_level(logging.WARNING, logger="typed_agent"):
        with ta.agent.override(model=FunctionModel(planted)):
            result = ta.agent.run_sync("How many paying customers?")
    assert result.output.sql.startswith("SELECT")
    assert result.output.value == 8319
    assert [r.getMessage() for r in caplog.records] == ["retry: DELETE"]
    retry = [p for m in result.all_messages() for p in m.parts
             if type(p).__name__ == "RetryFeedbackPart"]
    assert [(p.content, p.retry.attempt) for p in retry] == [
        ("Only read-only SELECT queries are allowed.", 1)]
