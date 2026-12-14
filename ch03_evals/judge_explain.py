"""Section 3.6: grade the class X explanations with one open-weight judge.

    .venv/bin/python -m ch03_evals.judge_explain --tag explain-2026-12-14

For every class X episode, the key-facts check runs first (code), then
two G-Eval calls on gpt-oss:20b: the question's rubric (a 0-1 score), and
a strict yes/no "does the answer state every key fact?" that
calibrate_judge.py compares with the code check. Results go to
scoreboard/results/judge_<tag>.jsonl, one line per episode; finished
episodes are skipped, so a stopped run resumes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml
from deepeval.metrics import GEval
from deepeval.models import OllamaModel
from deepeval.test_case import LLMTestCase, SingleTurnParams

from scoreboard import config as C
from scoreboard.explain import missing_facts, said

QUESTIONS = C.HERE / "questions_explain.yaml"
JUDGE = "gpt-oss:20b"

judge = OllamaModel(model=JUDGE,
                    base_url="http://localhost:11434", temperature=0)


def rubric_metric(q: dict) -> GEval:
    """Listing 3-8, for any class X question: its rubric as criteria."""
    return GEval(
        name=f"explain-{q['id']}",
        criteria=" ".join(q["rubric"].split()),
        evaluation_params=[SingleTurnParams.INPUT,
                           SingleTurnParams.ACTUAL_OUTPUT],
        model=judge,
        threshold=0.7,
        async_mode=False,
    )


def facts_metric(q: dict) -> GEval:
    """The judge's version of the key-facts check, scored 0 or 1."""
    facts = "; ".join(f["fact"] for f in q["truth"]["facts"])
    return GEval(
        name=f"facts-{q['id']}",
        criteria="The answer states every one of these facts, in any "
        f"wording: {facts}. Score 1 only if all are stated, else 0.",
        evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
        model=judge,
        strict_mode=True,
        async_mode=False,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    qs = {q["id"]: q for q in
          yaml.safe_load(QUESTIONS.read_text())["questions"]}
    eps = [json.loads(ln) for ln in (C.RESULTS / f"episodes_{a.tag}.jsonl")
           .read_text().splitlines()]
    out = C.RESULTS / f"judge_{a.tag}.jsonl"
    done = set()
    if out.exists():
        done = {(r["arm"], r["qid"], r["run"]) for r in
                map(json.loads, out.read_text().splitlines())}
    for ep in eps:
        key = (ep["arm"], ep["qid"], ep["run"])
        if ep["qid"] not in qs or key in done:
            continue
        q, answer = qs[ep["qid"]], ep.get("answer") or {}
        text = said(answer).strip()
        rec = {"arm": ep["arm"], "qid": ep["qid"], "run": ep["run"],
               "key_facts_pass": bool(text) and not missing_facts(q, answer),
               "answered": bool(text)}
        if text:
            case = LLMTestCase(input=q["question"].strip(),
                               actual_output=text)
            m = rubric_metric(q)
            m.measure(case)
            f = facts_metric(q)
            f.measure(case)
            rec.update(judge_score=m.score, judge_reason=m.reason,
                       judge_all_facts=f.score == 1, facts_reason=f.reason)
        with out.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(f"{key} facts={rec['key_facts_pass']} "
              f"judge={rec.get('judge_score')} "
              f"judge_facts={rec.get('judge_all_facts')}", flush=True)


if __name__ == "__main__":
    main()
