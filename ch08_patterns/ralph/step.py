"""One Ralph iteration: describe the first open staging column."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ch08_patterns import chain
from ch08_patterns.chain import describe
from scoreboard.context import _manifest

HERE = Path(__file__).parent
STATE = HERE / "columns.txt"
YML = Path(__file__).resolve().parents[2] / "opspulse_dbt" / "models" / \
    "staging" / "_staging.yml"
USAGE = {"input": 0, "output": 0, "requests": 0}


def _counted(agent) -> None:
    """Add every run's tokens to USAGE: the chain's agents are module
    globals, so the count needs no change to describe()."""
    run = agent.run_sync

    def wrapped(*a, **kw):
        result = run(*a, **kw)
        u = result.usage
        USAGE["input"] += u.input_tokens
        USAGE["output"] += u.output_tokens
        USAGE["requests"] += u.requests
        return result
    agent.run_sync = wrapped


_counted(chain.drafter)
_counted(chain.checker)


def open_columns() -> list[tuple[str, str]]:
    """Every staging column with no description."""
    from scoreboard.tools import sql_rows
    m = _manifest()
    described = set()
    for n in m["nodes"].values():
        if n.get("resource_type") != "model":
            continue
        for col, spec in (n.get("columns") or {}).items():
            if (spec or {}).get("description"):
                described.add((n["name"], col))
    _, rows = sql_rows(
        "SELECT table_name, column_name "
        "FROM opspulse.information_schema.columns "
        "WHERE table_schema = 'staging' "
        "ORDER BY table_name, ordinal_position")
    return [(t, c) for t, c in rows if (t, c) not in described]


def write_state() -> None:
    lines = [f"open {m}.{c}" for m, c in open_columns()]
    STATE.write_text("\n".join(lines) + ("\n" if lines else ""))


def first_open() -> tuple[str, str] | None:
    for line in STATE.read_text().splitlines():
        if line.startswith("open "):
            model, col = line[5:].split(".", 1)
            return model, col
    return None


def mark_done(model: str, col: str) -> None:
    key = f"{model}.{col}"
    lines = []
    for line in STATE.read_text().splitlines():
        if line == f"open {key}":
            lines.append(f"done {key}")
        else:
            lines.append(line)
    STATE.write_text("\n".join(lines) + "\n")


def main() -> None:
    if not STATE.exists() or not STATE.read_text().strip():
        write_state()
    item = first_open()
    if item is None:
        print(json.dumps({"done": True, "tokens": 0, "seconds": 0}))
        return
    model, col = item
    start = time.monotonic()
    snippet = describe(model, col)
    # Append under the model in _staging.yml; a person reviews the commit.
    text = YML.read_text()
    needle = f"  - name: {model}\n"
    insert = needle + snippet
    if needle in text and snippet not in text:
        text = text.replace(needle, insert, 1)
        YML.write_text(text)
    mark_done(model, col)
    rec = {"model": model, "column": col,
           "seconds": round(time.monotonic() - start, 1),
           "tokens": USAGE["input"] + USAGE["output"], **USAGE,
           "prompt_chars": len((HERE / "PROMPT.md").read_text()),
           "state_chars": len(STATE.read_text())}
    print(json.dumps(rec))


if __name__ == "__main__":
    main()
