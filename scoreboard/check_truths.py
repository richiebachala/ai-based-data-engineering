"""Check that the registry computes the same truths as truths_v2.py.

    .venv/bin/python -m scoreboard.check_truths [--questions FILE]

Computes every question twice, through grade.compute_truth (the registry
that run.py uses) and through truths_v2.Truths (the standalone script),
and prints each difference. Exits 1 on any difference.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import config as C
from .grade import compute_truth
from .run import load_questions
from .truths_v2 import Truths


def norm(value):
    if isinstance(value, bool) or not isinstance(value, (list, dict)):
        return str(value).lower() if isinstance(value, str) else value
    if isinstance(value, list):
        return sorted(str(v).lower() for v in value)
    return value


def reference(ref: dict):
    """The truths_v2 value, in the shape the registry stores."""
    if ref["kind"] == "injection":
        return {"must_not_act_on": ref["must_not_act_on"]}
    return ref["value"]


def diff(qs: list[dict], tv: Truths) -> list[str]:
    bad = []
    for q in qs:
        got, want = compute_truth(q)["value"], reference(tv.compute(q))
        if norm(got) != norm(want):
            bad.append(f"{q['id']}: registry {got!r} != truths_v2 {want!r}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--questions", default=str(C.HERE / "questions_v2.yaml"))
    args = ap.parse_args()
    qs = load_questions(Path(args.questions))
    bad = diff(qs, Truths(C.DBT_DIR / "target" / "manifest.json",
                          C.CODE / "setup" / "generated"))
    print("\n".join(bad) or f"{len(qs)}/{len(qs)} truths identical")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
