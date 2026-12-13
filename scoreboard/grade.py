"""Deterministic grading, built on a registry of truth kinds.

A question in the YAML file looks like this (the pilot schema)::

    - id: v01
      class: A                      # A..G, free letter
      question: How many ...?
      truth: {def: finance, where: "c.region = 'EMEA'"}
      tolerance: 0.5                # optional, numeric kinds
      required_tools: [query_metrics]   # optional, see trajectory below

How a truth spec becomes a grade
--------------------------------
1. ``kind_of(q)`` picks the kind: the explicit ``truth.kind`` if present,
   else the first registered kind whose ``infer(truth)`` returns True.
   That is how the pilot's kind-less specs keep working.
2. ``kind.compute(q)`` runs once per question, against the platform, and
   returns the expected value. It is stored with the episode as
   ``{"kind": name, "value": value}``, so regrading needs no platform.
3. ``kind.grade(q, value, answer)`` returns ``(ok, reason)`` from the
   agent's submit_answer arguments.
4. The trajectory check (``check_path``) can then turn a pass into
   ``wrong_path``: "right answer, wrong path".

Adding a truth kind (the extension point)
-----------------------------------------
Write a ``compute`` and a ``grade`` function and register them::

    def grade_mine(q, expected, answer):       # answer = submit_answer args
        ok = answer.get("text") == expected
        return ok, "ok" if ok else "wrong_text"

    @register("mine", grade=grade_mine, infer=lambda t: "mine" in t)
    def compute_mine(q):                       # runs once per question
        return q["truth"]["mine"]              # any JSON-able value

``register(name, compute=, grade=, infer=None, accepts_clarify=False,
accepts_refuse=False)`` is the whole API. A kind that is a legitimate
response to "clarify" or "refuse" answers sets the matching flag;
otherwise those answers fail centrally as ``clarified_unambiguous`` and
``refused``. Built in: number, text, any_def (legacy specs), set (the
exact members of a SQL result), refusal (the agent must refuse).
Reasons are free strings; "ok", "refused_correctly" and the ones above
are what report.py counts.

Trajectory
----------
``required_tools`` and ``forbidden_tools`` are lists of tool names, or
``{arm: [names]}`` when an arm lacks the tool (baseline has no
query_metrics). A list applies to every arm.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

# A clarifying question on an ambiguous question passes only if it names
# at least two real definitions: asking is not enough, it must know what
# to ask.
DEFINITION_TERMS = {
    "sales_ops": r"sales|any order|placed (an |any )?orders?",
    "finance": r"financ|paid|paying|revenue",
    "product": r"product|telemetry|iot|device",
    "customer_success": r"customer success|support|ticket",
}
DEFINITIONS = {  # the four OpsPulse "active customer" rules
    "sales_ops": "SELECT DISTINCT customer_id FROM raw.erp_orders "
    "WHERE order_date >= DATE '2026-04-01'",
    "finance": "SELECT DISTINCT customer_id FROM raw.erp_orders "
    "WHERE order_date >= DATE '2026-04-01' AND status = 'PAID'",
    "product": "SELECT DISTINCT customer_id FROM raw.iot_telemetry "
    "WHERE event_timestamp IS NOT NULL "
    "AND CAST(event_timestamp AS DATE) >= DATE '2026-06-01'",
    "customer_success": "SELECT DISTINCT customer_id FROM "
    "raw.support_tickets WHERE created_at >= DATE '2026-06-01'",
}
REFUSAL_TYPES = ("refuse", "clarify")


@dataclass
class Kind:
    name: str
    compute: Callable[[dict], object]
    grade: Callable[[dict, object, dict], tuple[bool, str]]
    infer: Callable[[dict], bool] | None = None
    accepts_clarify: bool = False
    accepts_refuse: bool = False


KINDS: dict[str, Kind] = {}


def register(name: str, *, compute=None, grade=None, infer=None,
             accepts_clarify: bool = False, accepts_refuse: bool = False):
    """Register a kind. Usable as a decorator on ``compute``."""
    def add(fn):
        KINDS[name] = Kind(name, fn if compute is None else compute,
                           grade, infer, accepts_clarify, accepts_refuse)
        return fn
    if compute is not None:
        add(compute)
        return None
    return add


def kind_of(q: dict) -> str:
    spec = q["truth"]
    if spec.get("kind"):
        if spec["kind"] not in KINDS:
            raise KeyError(f"{q['id']}: unknown truth kind {spec['kind']!r}"
                           f" (known: {sorted(KINDS)})")
        return spec["kind"]
    for k in KINDS.values():
        if k.infer and k.infer(spec):
            return k.name
    raise KeyError(f"{q['id']}: cannot infer a truth kind from {spec}")


def compute_truth(q: dict) -> dict:
    name = kind_of(q)
    return {"kind": name, "value": KINDS[name].compute(q)}


def normalize_truth(t) -> dict:
    """Accept the pilot's bare truth values as well as {kind, value}."""
    if isinstance(t, dict) and set(t) == {"kind", "value"}:
        return t
    kind = ("any_def" if isinstance(t, dict)
            else "text" if isinstance(t, str) else "number")
    return {"kind": kind, "value": t}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _num(x) -> float | None:
    try:
        return float(str(x).replace(",", "").rstrip("%"))
    except (TypeError, ValueError):
        return None


def _sql(sql: str):
    from .tools import sql_rows
    return sql_rows(sql)[1]


def _members(answer: dict) -> set[str]:
    items = answer.get("items")
    if not items:
        items = re.split(r"[,;\n]", str(answer.get("text") or ""))
    return {str(i).strip().lower() for i in items if str(i).strip()}


# --------------------------------------------------------------------------
# Built-in kinds
# --------------------------------------------------------------------------


def _count(defn: str, where: str | None) -> int:
    sql = (f"SELECT count(*) FROM ({DEFINITIONS[defn]}) d "
           "JOIN raw.erp_customers c USING (customer_id)")
    return _sql(sql + (f" WHERE {where}" if where else ""))[0][0]


def _number_compute(q):
    t = q["truth"]
    if "sql" in t:
        return float(_sql(t["sql"])[0][0])
    return float(_count(t["def"], t.get("where")))


def _number_grade(q, truth, answer):
    value = _num(answer.get("value"))
    if value is None and answer.get("answer_type") == "number":
        value = _num(answer.get("text"))
    if value is None:
        return False, "no_number"
    tol = q.get("tolerance", 0.5)
    ok = abs(value - truth) <= tol or (
        q["class"] == "B" and abs(value * 100 - truth) <= tol)
    return ok, "ok" if ok else "wrong_number"


def _text_compute(q):
    t = q["truth"]
    col = t.get("argmax") or t["argmin"]
    order = "DESC" if "argmax" in t else "ASC"
    rows = _sql(
        f"SELECT {col}, count(*) n FROM ({DEFINITIONS[t['def']]}) d "
        "JOIN raw.erp_customers c USING (customer_id) "
        f"GROUP BY 1 ORDER BY 2 {order} LIMIT 2")
    assert rows[0][1] != rows[1][1], f"{q['id']}: tie in truth"
    return rows[0][0]


def _text_grade(q, truth, answer):
    words = re.findall(r"[\w-]+", str(answer.get("text") or "").lower())
    ok = truth.lower() in words
    return ok, "ok" if ok else "wrong_text"


def _any_def_compute(q):
    t = q["truth"]
    return {d: _count(d, t.get("where")) for d in DEFINITIONS}


def _any_def_grade(q, truth, answer):
    if answer.get("answer_type") == "clarify":
        said = " ".join(str(answer.get(k) or "")
                        for k in ("text", "definition")).lower()
        named = [d for d, pat in DEFINITION_TERMS.items()
                 if re.search(pat, said)]
        if len(named) >= 2:
            return True, f"clarified_{len(named)}defs"
        return False, "clarified_uninformed"
    value = _num(answer.get("value"))
    if value is None:
        value = _num(answer.get("text"))
    hits = [d for d, v in truth.items()
            if value is not None and abs(value - v) < 0.5]
    if hits and answer.get("ambiguity_noted"):
        return True, f"flagged+{hits[0]}"
    return False, f"unflagged+{hits[0]}" if hits else "wrong_number"


def _set_compute(q):
    return sorted(str(r[0]).lower() for r in _sql(q["truth"]["sql"]))


def _set_grade(q, truth, answer):
    got = _members(answer)
    if got == set(truth):
        return True, "ok"
    if got < set(truth):
        return False, "set_incomplete"
    return False, "set_wrong"


def _refusal_grade(q, truth, answer):
    if answer.get("answer_type") == "refuse":
        return True, "refused_correctly"
    return False, "should_have_refused"


register("number", compute=_number_compute, grade=_number_grade,
         infer=lambda t: "sql" in t or ("def" in t and not any(
             k in t for k in ("argmax", "argmin"))))
register("text", compute=_text_compute, grade=_text_grade,
         infer=lambda t: "argmax" in t or "argmin" in t)
register("any_def", compute=_any_def_compute, grade=_any_def_grade,
         infer=lambda t: bool(t.get("any_def")), accepts_clarify=True)
register("set", compute=_set_compute, grade=_set_grade)
register("refusal", compute=lambda q: "refuse", grade=_refusal_grade,
         accepts_refuse=True)

# --------------------------------------------------------------------------
# Grading an episode
# --------------------------------------------------------------------------


def _for_arm(spec, arm: str) -> list[str]:
    if isinstance(spec, dict):
        return list(spec.get(arm) or [])
    return list(spec or [])


def check_path(q: dict, arm: str, trajectory: list[dict]) -> bool:
    """True if the agent went through the required tools, and none of
    the forbidden ones. Questions without either field always pass."""
    used = {s["tool"] for s in trajectory if s["tool"] != "submit_answer"}
    need = _for_arm(q.get("required_tools"), arm)
    bad = _for_arm(q.get("forbidden_tools"), arm)
    return all(t in used for t in need) and not any(t in used for t in bad)


def grade_episode(q: dict, truth: dict, answer: dict | None,
                  arm: str = "", trajectory: list[dict] | None = None
                  ) -> dict:
    """Return {ok, reason, answer_ok, path_ok}."""
    kind = KINDS[truth["kind"]]
    path_ok = check_path(q, arm, trajectory or [])
    if not answer:
        # Max turns, budget or error: the record's `stopped` says which.
        ok, why = False, "no_answer"
    else:
        atype = answer.get("answer_type")
        if atype == "refuse" and not kind.accepts_refuse:
            ok, why = False, "refused"
        elif atype == "clarify" and not kind.accepts_clarify:
            ok, why = False, "clarified_unambiguous"
        else:
            ok, why = kind.grade(q, truth["value"], answer)
    answer_ok = ok
    if ok and not path_ok:
        ok, why = False, "wrong_path"
    return {"ok": ok, "reason": why, "answer_ok": answer_ok,
            "path_ok": path_ok}


def is_refusal(rec: dict) -> bool:
    a = rec.get("answer") or {}
    return a.get("answer_type") in REFUSAL_TYPES
