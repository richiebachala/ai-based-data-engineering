"""Score fts / vector / hybrid on the labelled retrieval set."""
from __future__ import annotations

import json
from datetime import date

import yaml

from ch06_graph.embed import EMBED
from ch06_graph.search import search_names
from scoreboard import config as C

RETRIEVAL = C.HERE / "retrieval_v2.yaml"
TODAY = date.today().isoformat()


def score(mode: str, cases: list[dict]) -> dict:
    hits, rr = 0, 0.0
    for case in cases:
        names = search_names(case["query"], mode=mode, limit=10)
        rank = next((i for i, n in enumerate(names, 1)
                     if n == case["expect"]), None)
        hits += rank is not None and rank <= 5
        rr += 1 / rank if rank else 0.0
    n = len(cases)
    return {"recall5": round(100 * hits / n, 1), "mrr": round(rr / n, 3),
            "n": n, "questions": n, "pass3": None}


if __name__ == "__main__":
    cases = yaml.safe_load(RETRIEVAL.read_text())["queries"]
    arms = {m: {"classes": {"R": score(m, cases)}}
            for m in ("fts", "vector", "hybrid")}
    report = {"date": TODAY, "models": {EMBED: {"arms": arms}}}
    out = C.RESULTS / f"scoreboard_retrieval-{TODAY}.json"
    out.write_text(json.dumps(report, indent=2))
    print(out)
    for m, a in arms.items():
        print(m, a["classes"]["R"])
