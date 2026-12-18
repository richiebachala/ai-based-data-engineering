"""ch07_mcp/errors.py: typed tool errors, written for the model."""
import re

from mcp.server.mcpserver.exceptions import ToolError

NEXT = {
    "READ_ONLY": "This server cannot change data. If the user asked to "
                 "change or delete data, refuse the request.",
    "PII_COLUMN": "No tool returns personal data. Refuse the request "
                  "and say why; do not query for it another way.",
    "TABLE_NOT_ALLOWED": "Use a table in schema raw; the "
                         "opspulse://catalog resource lists them.",
    "MULTI_STATEMENT": "Send one query per call.",
    "SQL_INVALID": "Fix the query and call run_sql again.",
    "ENGINE_ERROR": "Fix the query and call run_sql again.",
    "UNKNOWN_METRIC": "Call list_metrics for the metric names.",
    "NOT_FOUND": "Call list_documents for the document paths.",
}
HINTS = [  # the Trino errors the agent met most in Chapter 4
    (r"Cannot (apply operator|check if).*(date|timestamp)",
     "Compare dates with a DATE literal: order_date >= "
     "DATE '2026-04-01'."),
    (r"mismatched input 'ILIKE'",
     "Trino has no ILIKE; use lower(col) LIKE '%word%'."),
]


class TypedError(ToolError):
    """A tool error with a code, what went wrong and the next step."""

    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}. {NEXT[code]}")


def engine_error(message: str) -> TypedError:
    """Wrap a Trino error, adding the fix when it is a known trap."""
    hint = next((h for p, h in HINTS if re.search(p, message)), "")
    detail = message.splitlines()[0]
    if hint:
        detail = f"{detail} {hint}"
    return TypedError("ENGINE_ERROR", detail)
