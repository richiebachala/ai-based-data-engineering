"""Chapter 8 scoreboard strategies: self-correction and majority vote.

Self-correction re-runs the last run_sql / query_metrics call. If that
call errored or returned no rows, the agent gets one extra episode with
the replay pasted in. Majority vote runs the same question k times and
submits the most common answer.
"""

from __future__ import annotations

import json
from collections import Counter

from . import tools as T

DATA_TOOLS = ("run_sql", "query_metrics")


def last_data_call(traj: list[dict] | None) -> dict | None:
    for rec in reversed(traj or []):
        if rec.get("tool") in DATA_TOOLS:
            return rec
    return None


def empty_or_error(result: str | None) -> bool:
    text = (result or "").strip()
    if not text:
        return True
    head = text.splitlines()[0][:80].lower()
    if head.startswith("error") or "typederror" in head:
        return True
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return len(lines) <= 1  # header only, or a single error line


def replay_call(call: dict) -> str:
    args = call.get("args") or {}
    if not isinstance(args, dict):
        return f"ERROR: could not replay {call.get('tool')}"
    tool = call.get("tool")
    if tool == "run_sql":
        return T.tool_run_sql(args.get("query") or args.get("sql") or "")
    if tool == "query_metrics":
        metrics = args.get("metrics") or []
        if isinstance(metrics, str):
            metrics = [metrics]
        return T.tool_query_metrics(
            metrics, args.get("group_by"), args.get("filters"))
    return f"ERROR: not a data tool: {tool}"


def answer_key(answer) -> str:
    if not isinstance(answer, dict):
        return json.dumps(answer, default=str, sort_keys=True)
    keep = {k: answer.get(k) for k in
            ("answer_type", "value", "text", "items")}
    return json.dumps(keep, default=str, sort_keys=True)


def majority(answers: list) -> tuple[object, int]:
    """Return (winning answer, votes). Ties break toward the first winner
    in Counter's order, then the earliest answer with that key."""
    valid = [a for a in answers if a is not None]
    if not valid:
        return None, 0
    keys = [answer_key(a) for a in valid]
    winner_key, n = Counter(keys).most_common(1)[0]
    for a in valid:
        if answer_key(a) == winner_key:
            return a, n
    return valid[0], 1


def retry_prompt(question: str, call: dict, replay: str) -> str:
    tool = call.get("tool")
    return (
        f"{question}\n\nYour previous {tool} returned no usable rows. "
        f"The harness re-ran it:\n{replay[:1500]}\n"
        "Submit a corrected answer. Do not repeat a query that returns "
        "this result."
    )
