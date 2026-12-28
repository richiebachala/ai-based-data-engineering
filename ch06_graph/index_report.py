"""ch06_graph/index_report.py: time and count the index run as a report.

Runs the two model steps of the Chapter 6 index, extraction (extract.py)
and community summaries (communities.py), and writes
scoreboard/results/scoreboard_index-<date>.json: model gemma4:12b, arm
index, class IDX, seconds and tokens per step. The tag starts with
"index-", one of render.AUX, so it never replaces a main reading.

Both steps write to the graph schema (MENTIONS edges, community nodes).
Point SB_PG_DSN at a scratch copy of it; the shared database is refused
unless --shared is given.

    SB_PG_DSN=postgresql://opspulse:opspulse@localhost:5432/opspulse_x \
      .venv/bin/python -m ch06_graph.index_report
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import time

from pydantic_ai import Agent

from ch06_graph import communities, extract
from scoreboard import config as C
from scoreboard.context import pg

USAGE = {"input": 0, "output": 0, "requests": 0}
_run_sync = Agent.run_sync


def _counted(self, *a, **kw):
    """Every agent's run, including the one extract.py builds per
    document, adds its tokens to USAGE."""
    result = _run_sync(self, *a, **kw)
    u = result.usage
    USAGE["input"] += u.input_tokens
    USAGE["output"] += u.output_tokens
    USAGE["requests"] += u.requests
    return result


def _step(fn) -> dict:
    before = dict(USAGE)
    start = time.monotonic()
    fn()
    return {"seconds": round(time.monotonic() - start, 1),
            "input_tokens": USAGE["input"] - before["input"],
            "output_tokens": USAGE["output"] - before["output"],
            "requests": USAGE["requests"] - before["requests"]}


def _count(sql: str) -> int:
    with pg() as conn:
        return conn.execute(sql).fetchone()[0]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--shared", action="store_true",
                    help="allow the shared database (rewrites its graph)")
    a = ap.parse_args()
    if "SB_PG_DSN" not in os.environ and not a.shared:
        raise SystemExit("set SB_PG_DSN to a scratch copy, or --shared")
    Agent.run_sync = _counted
    with pg() as conn:   # a fresh extraction, not ON CONFLICT no-ops
        conn.execute("DELETE FROM graph.edges WHERE relation = 'MENTIONS'")
        conn.commit()
    ext = _step(extract.main)
    ext["edges"] = _count("SELECT count(*) FROM graph.edges "
                          "WHERE relation = 'MENTIONS'")
    summ = _step(communities.index_communities)
    summ["communities"] = _count("SELECT count(*) FROM graph.nodes "
                                 "WHERE kind = 'community'")
    total = {k: ext[k] + summ[k] for k in
             ("seconds", "input_tokens", "output_tokens", "requests")}
    day = datetime.date.today().isoformat()
    report = {
        "schema": 1, "date": day, "questions": "index", "episodes": None,
        "settings": {"database": C.PG_DSN.rsplit("/", 1)[-1]},
        "models": {"gemma4:12b": {
            "settings": {"model": "gemma4:12b",
                         "base_url": "http://localhost:11434/v1"},
            "arms": {"index": {"classes": {
                "IDX": {"extract": ext, "summaries": summ, **total},
                "all": total}}}}},
    }
    out = C.RESULTS / f"scoreboard_index-{day}.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["models"]["gemma4:12b"]["arms"], indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
