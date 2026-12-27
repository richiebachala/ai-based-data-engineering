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


def mark_done(model: str, col: str, status: str = "done") -> None:
    key = f"{model}.{col}"
    lines = []
    for line in STATE.read_text().splitlines():
        if line == f"open {key}":
            lines.append(f"{status} {key}")
        else:
            lines.append(line)
    STATE.write_text("\n".join(lines) + "\n")


def add_column(text: str, model: str, col: str, snippet: str) -> str:
    """Put the column under the model's columns: key (adding the key when
    the model has none). describe() returns the description unquoted, and
    a description with ": " in it is not valid YAML, so it is re-quoted
    (a JSON string is a YAML double-quoted scalar)."""
    desc = snippet.split("description: ", 1)[1].strip()
    entry = (f"      - name: {col}\n"
             f"        description: {json.dumps(desc)}\n")
    lines = text.splitlines(keepends=True)
    try:
        top = lines.index(f"  - name: {model}\n")
    except ValueError:
        raise SystemExit(f"{model} not in {YML.name}")
    end = next((i for i in range(top + 1, len(lines))
                if lines[i].startswith("  - ")
                or not lines[i].startswith(" ")), len(lines))
    block = lines[top:end]
    if any(ln.strip() == f"- name: {col}" for ln in block):
        return text                           # already described
    if "    columns:\n" in block:
        at = top + block.index("    columns:\n") + 1
        lines[at:at] = [entry]
    else:
        lines[end:end] = ["    columns:\n", entry]
    return "".join(lines)


def main() -> None:
    if not STATE.exists() or not STATE.read_text().strip():
        write_state()
    item = first_open()
    if item is None:
        print(json.dumps({"done": True, "tokens": 0, "seconds": 0}))
        return
    model, col = item
    start = time.monotonic()
    try:
        snippet = describe(model, col)
    except ValueError as e:   # a gate refused the draft: leave it to a
        mark_done(model, col, "fail")   # person, go on to the next one
        error = str(e)[:300]
    else:
        # Add under the model in _staging.yml; a person reviews the commit.
        YML.write_text(add_column(YML.read_text(), model, col, snippet))
        mark_done(model, col)
        error = None
    rec = {"model": model, "column": col, "error": error,
           "seconds": round(time.monotonic() - start, 1),
           "tokens": USAGE["input"] + USAGE["output"], **USAGE,
           "prompt_chars": len((HERE / "PROMPT.md").read_text()),
           "state_chars": len(STATE.read_text())}
    print(json.dumps(rec))


if __name__ == "__main__":
    main()
