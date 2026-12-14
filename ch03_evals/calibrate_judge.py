"""Listing 3-9: agreement between the judge and the key-facts check.

    .venv/bin/python -m ch03_evals.calibrate_judge --tag explain-2026-12-14
    .venv/bin/python -m ch03_evals.calibrate_judge --labels my_labels.csv \
        --tag explain-2026-12-14      # your labels instead of the code

Writes scoreboard/results/scoreboard_judge-<tag>.json in the report's
schema (model gpt-oss:20b, arm judge, class X), so the chapter's
{{sb:...}} markers can print kappa.
"""

from __future__ import annotations

import argparse
import csv
import json

from scoreboard import config as C


def cohen_kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return (observed - expected) / (1 - expected)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tag", required=True)
    ap.add_argument("--labels", help="CSV: arm,qid,run,label (1 or 0)")
    a = ap.parse_args()
    recs = [json.loads(ln) for ln in (C.RESULTS / f"judge_{a.tag}.jsonl")
            .read_text().splitlines()]
    recs = [r for r in recs if r["answered"]]
    if a.labels:
        with open(a.labels) as fh:
            mine = {(r["arm"], r["qid"], int(r["run"])): r["label"] == "1"
                    for r in csv.DictReader(fh)}
        recs = [r for r in recs if (r["arm"], r["qid"], r["run"]) in mine]
        reference = [mine[(r["arm"], r["qid"], r["run"])] for r in recs]
    else:
        reference = [r["key_facts_pass"] for r in recs]
    key_facts_pass = reference
    judge_says_all_four = [r["judge_all_facts"] for r in recs]

    kappa = cohen_kappa(key_facts_pass, judge_says_all_four)
    print(f"judge vs key-facts check: kappa = {kappa:.2f}")

    n = len(recs)
    agree = sum(x == y for x, y in zip(key_facts_pass, judge_says_all_four))
    cell = {"n": n, "kappa": round(kappa, 3),
            "agreement": round(100 * agree / n, 1),
            "key_facts_pass_rate": round(100 * sum(key_facts_pass) / n, 1),
            "judge_facts_pass_rate":
                round(100 * sum(judge_says_all_four) / n, 1),
            "judge_rubric_pass_rate": round(100 * sum(
                (r["judge_score"] or 0) >= 0.7 for r in recs) / n, 1)}
    print(json.dumps(cell))
    if not a.labels:
        sb = {"schema": 1, "date": a.tag, "questions":
              "questions_explain.yaml", "episodes": f"judge_{a.tag}.jsonl",
              "models": {"gpt-oss:20b": {"settings": {}, "arms": {
                  "judge": {"classes": {"X": cell}}}}}}
        path = C.RESULTS / f"scoreboard_judge-{a.tag}.json"
        path.write_text(json.dumps(sb, indent=1))
        print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
