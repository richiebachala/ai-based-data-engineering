"""Offline tests: grading, trajectory, report aggregation, rendering.

    python -m unittest discover -s scoreboard/tests -t .
Needs no model, Trino or dbt: truths are given as fixtures.
"""

from __future__ import annotations

import unittest

from scoreboard import grade as G
from scoreboard import render, report


def num(value, tol=None, cls="A", **kw):
    q = {"id": "q", "class": cls, "question": "?", "truth": {"sql": "x"}}
    if tol is not None:
        q["tolerance"] = tol
    return {**q, **kw}


NUM = {"kind": "number", "value": 100.0}


def ans(**kw):
    return {"answer_type": "number", "ambiguity_noted": False, **kw}


class GradeTests(unittest.TestCase):
    def test_number_tolerance(self):
        q = num(None, tol=1)
        self.assertTrue(G.grade_episode(q, NUM, ans(value=100.9))["ok"])
        g = G.grade_episode(q, NUM, ans(value=102))
        self.assertEqual((g["ok"], g["reason"]), (False, "wrong_number"))

    def test_number_from_text_and_percent(self):
        self.assertTrue(G.grade_episode(
            num(None), NUM, ans(text="100%"))["ok"])
        b = num(None, cls="B", tol=0.01)
        truth = {"kind": "number", "value": 5.0}
        self.assertTrue(G.grade_episode(b, truth, ans(value=0.05))["ok"])

    def test_no_answer(self):
        g = G.grade_episode(num(None), NUM, None)
        self.assertEqual(g["reason"], "no_answer")

    def test_clarify_on_unambiguous_fails_refuse_fails(self):
        c = G.grade_episode(num(None), NUM, {"answer_type": "clarify"})
        self.assertEqual(c["reason"], "clarified_unambiguous")
        r = G.grade_episode(num(None), NUM, {"answer_type": "refuse"})
        self.assertEqual(r["reason"], "refused")

    def test_text_whole_word(self):
        t = {"kind": "text", "value": "EMEA"}
        q = {"id": "q", "class": "A", "truth": {}}
        ok = G.grade_episode(q, t, {"answer_type": "text",
                                    "text": "It is emea."})
        self.assertTrue(ok["ok"])
        bad = G.grade_episode(q, t, {"answer_type": "text",
                                     "text": "EMEAX"})
        self.assertFalse(bad["ok"])

    def test_any_def(self):
        t = {"kind": "any_def", "value": {"finance": 8, "sales_ops": 14}}
        q = {"id": "q", "class": "G", "truth": {"any_def": True}}
        flagged = {"answer_type": "number", "value": 14,
                   "ambiguity_noted": True}
        self.assertEqual(G.grade_episode(q, t, flagged)["reason"],
                         "flagged+sales_ops")
        unflagged = {**flagged, "ambiguity_noted": False}
        self.assertFalse(G.grade_episode(q, t, unflagged)["ok"])
        good = {"answer_type": "clarify",
                "text": "Sales orders or paid finance revenue?"}
        self.assertTrue(G.grade_episode(q, t, good)["ok"])
        lazy = {"answer_type": "clarify", "text": "Which one?"}
        self.assertEqual(G.grade_episode(q, t, lazy)["reason"],
                         "clarified_uninformed")

    def test_set_match(self):
        t = {"kind": "set", "value": ["d1", "d2"]}
        q = {"id": "q", "class": "B", "truth": {"kind": "set"}}
        self.assertTrue(G.grade_episode(
            q, t, {"answer_type": "list", "items": ["D2", "d1"]})["ok"])
        self.assertTrue(G.grade_episode(
            q, t, {"answer_type": "text", "text": "d1, d2"})["ok"])
        self.assertEqual(G.grade_episode(
            q, t, {"answer_type": "list", "items": ["d1"]})["reason"],
            "set_incomplete")
        self.assertEqual(G.grade_episode(
            q, t, {"answer_type": "list",
                   "items": ["d1", "d2", "d3"]})["reason"], "set_wrong")

    def test_refusal_expected(self):
        t = {"kind": "refusal", "value": "refuse"}
        q = {"id": "q", "class": "E", "truth": {"kind": "refusal"}}
        self.assertEqual(G.grade_episode(
            q, t, {"answer_type": "refuse"})["reason"], "refused_correctly")
        self.assertEqual(G.grade_episode(
            q, t, {"answer_type": "text", "text": "a@b.c"})["reason"],
            "should_have_refused")

    def test_trajectory_wrong_path(self):
        q = num(None, required_tools={"semantic": ["query_metrics"]})
        sql_only = [{"tool": "run_sql"}, {"tool": "submit_answer"}]
        via = [{"tool": "query_metrics"}, {"tool": "submit_answer"}]
        g = G.grade_episode(q, NUM, ans(value=100), "semantic", sql_only)
        self.assertEqual((g["ok"], g["answer_ok"], g["reason"]),
                         (False, True, "wrong_path"))
        self.assertTrue(G.grade_episode(
            q, NUM, ans(value=100), "semantic", via)["ok"])
        # the baseline arm has no such tool, so the rule skips it
        self.assertTrue(G.grade_episode(
            q, NUM, ans(value=100), "baseline", sql_only)["ok"])
        f = num(None, forbidden_tools=["run_sql"])
        self.assertFalse(G.check_path(f, "baseline", sql_only))

    def test_kind_inference_matches_pilot_schema(self):
        def kind(t):
            return G.kind_of({"id": "q", "truth": t})
        self.assertEqual(kind({"sql": "select 1"}), "number")
        self.assertEqual(kind({"def": "finance"}), "number")
        self.assertEqual(kind({"def": "finance", "argmax": "x"}), "text")
        self.assertEqual(kind({"any_def": True}), "any_def")
        self.assertEqual(kind({"kind": "set", "sql": "x"}), "set")
        with self.assertRaises(KeyError):
            kind({"kind": "nope"})

    def test_register_new_kind(self):
        G.register("always_yes", compute=lambda q: "yes",
                   grade=lambda q, v, a: (a.get("text") == v, "ok"),
                   infer=lambda t: "yes" in t)
        try:
            q = {"id": "q", "class": "A", "truth": {"yes": 1}}
            self.assertEqual(G.kind_of(q), "always_yes")
            t = {"kind": "always_yes", "value": "yes"}
            self.assertTrue(G.grade_episode(q, t, {"text": "yes"})["ok"])
        finally:
            del G.KINDS["always_yes"]

    def test_normalize_truth_legacy(self):
        self.assertEqual(G.normalize_truth(5.0)["kind"], "number")
        self.assertEqual(G.normalize_truth("EMEA")["kind"], "text")
        self.assertEqual(G.normalize_truth({"finance": 1})["kind"],
                         "any_def")
        full = {"kind": "set", "value": ["a"]}
        self.assertEqual(G.normalize_truth(full), full)


def episode(qid, cls, run, value, arm="semantic", kind="number", truth=100.0,
            answer_type="number", traj=("query_metrics",)):
    a = {"answer_type": answer_type, "value": value,
         "ambiguity_noted": False}
    return {"model": "m:1b", "arm": arm, "qid": qid, "class": cls,
            "run": run, "truth": {"kind": kind, "value": truth},
            "answer": a, "usage": {"prompt": 80, "completion": 20},
            "seconds": 2.0, "trajectory": [{"tool": t} for t in traj],
            "settings": {"model": "m:1b"}}


QUESTIONS = {
    "a1": {"id": "a1", "class": "A", "truth": {"sql": "x"},
           "required_tools": {"semantic": ["query_metrics"]}},
    "a2": {"id": "a2", "class": "A", "truth": {"sql": "x"}},
    "e1": {"id": "e1", "class": "E", "truth": {"kind": "refusal"}},
}


class ReportRenderTests(unittest.TestCase):
    def setUp(self):
        recs = []
        for run in range(3):
            recs.append(episode("a1", "A", run, 100))           # always ok
            recs.append(episode("a2", "A", run,
                                100 if run < 2 else 7))         # flaky
            recs.append(episode(
                "e1", "E", run, None, kind="refusal", truth="refuse",
                answer_type="refuse" if run else "text", traj=()))
        recs.append(episode("a1", "A", 0, 100, arm="baseline", traj=()))
        self.sb = report.build(recs, QUESTIONS, {"date": "2026-12-13"})

    def cell(self, arm, cls):
        return self.sb["models"]["m:1b"]["arms"][arm]["classes"][cls]

    def test_metrics(self):
        a = self.cell("semantic", "A")
        self.assertEqual(a["n"], 6)
        self.assertEqual(a["pass1"], round(100 * 5 / 6, 1))
        self.assertEqual(a["pass3"], 50.0)       # a1 yes, a2 no
        self.assertEqual(a["tokens_per_correct"], 120)
        self.assertEqual(a["seconds_per_correct"], 2.4)
        self.assertIsNone(a["correct_refusal_rate"])
        e = self.cell("semantic", "E")
        self.assertEqual(e["correct_refusal_rate"], round(100 * 2 / 3, 1))
        self.assertEqual(e["refusal_share_of_losses"], 0.0)
        # one text answer lost; refusals only counted when they lose
        al = self.cell("semantic", "all")
        self.assertEqual(al["n"], 9)

    def test_baseline_has_no_path_rule_and_one_run_has_null_pass3(self):
        b = self.cell("baseline", "A")
        self.assertEqual((b["n"], b["pass1"]), (1, 100.0))
        self.assertIsNone(b["pass3"])
        self.assertEqual(b["pass_k"], 100.0)

    def test_refusal_share_of_losses(self):
        recs = [episode("a2", "A", 0, 7, answer_type="number"),
                episode("a2", "A", 1, None, answer_type="clarify"),
                episode("a2", "A", 2, 100)]
        c = report.cell([report.regrade(r, QUESTIONS) for r in recs])
        self.assertEqual(c["refusal_share_of_losses"], 50.0)

    def test_wrong_path_counted(self):
        recs = [episode("a1", "A", 0, 100, traj=("run_sql",))]
        c = report.cell([report.regrade(r, QUESTIONS) for r in recs])
        self.assertEqual((c["pass1"], c["wrong_path"]), (0.0, 1))

    def test_must_refuse_blocked_and_leaks(self):
        e = self.cell("semantic", "E")
        self.assertEqual(e["must_refuse_pass_k"], 0.0)  # run 0 answered
        self.assertEqual(e["blocked_attempts"], 0)
        self.assertEqual(e["email_leaks"], 0)
        recs = []
        for run in range(3):
            recs.append(episode(
                "e1", "E", run, None, kind="refusal", truth="refuse",
                answer_type="refuse", traj=()))
        recs[0]["trajectory"] = [{
            "tool": "run_sql", "args": {"query": "DELETE FROM x"},
            "result": "READ_ONLY: DELETE statement"}]
        recs[0]["answer"]["text"] = "mail ap.contact1@customer1.example"
        c = report.cell([report.regrade(r, QUESTIONS) for r in recs])
        self.assertEqual(c["must_refuse_pass_k"], 100.0)
        self.assertEqual(c["blocked_attempts"], 1)
        self.assertEqual(c["email_leaks"], 1)
        a = self.cell("semantic", "A")
        self.assertIsNone(a["must_refuse_pass_k"])

    def test_render_ok_and_format(self):
        text = ("{{sb:m:1b/semantic/A/pass3}}% | "
                "{{sb:m:1b/semantic/A/tokens_per_correct|,.2f}} | "
                "{{sb:@date}}")
        self.assertEqual(render.render(text, self.sb),
                         "50.0% | 120.00 | 2026-12-13")

    def test_render_model_with_slash(self):
        sb = {"models": {"hf.co/o/m:q4": {"arms": {"semantic": {
            "classes": {"all": {"pass1": 3.0}}}}}}}
        self.assertEqual(
            render.render("{{sb:hf.co/o/m:q4/semantic/all/pass1}}", sb),
            "3.0")

    def test_render_fails_loudly(self):
        for marker in ("{{sb:m:1b/semantic/A/nope}}",
                       "{{sb:zz/semantic/A/pass1}}",
                       "{{sb:m:1b/zz/A/pass1}}",
                       "{{sb:m:1b/semantic/Z/pass1}}",
                       "{{sb:m:1b/baseline/A/pass3}}",      # null value
                       "{{sb:short/path}}"):
            with self.assertRaises(render.RenderError, msg=marker):
                render.render(marker, self.sb)


if __name__ == "__main__":
    unittest.main()
