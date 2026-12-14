"""Class X (explain questions): the key-facts grader.

An explanation passes the code check when it states every key fact:
each fact's regular expression must match the answer's text or its
definition, case-insensitively. Wording is free; the facts are not.
The LLM judge (ch03_evals/judge_explain.py) grades what is left.
"""

from __future__ import annotations

import re

from .grade import register


def said(answer: dict) -> str:
    return " ".join(str(answer.get(k) or "")
                    for k in ("text", "definition"))


def _compute(q):
    return [f["fact"] for f in q["truth"]["facts"]]


def missing_facts(q: dict, answer: dict) -> list[str]:
    text = said(answer)
    return [f["fact"] for f in q["truth"]["facts"]
            if not re.search(f["pattern"], text, re.I)]


def _grade(q, truth, answer):
    missing = missing_facts(q, answer)
    if not said(answer).strip():
        return False, "no_text"
    return (True, "ok") if not missing else (
        False, f"missing_{len(missing)}_of_{len(truth)}")


register("key_facts", compute=_compute, grade=_grade)
