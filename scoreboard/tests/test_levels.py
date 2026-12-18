"""Offline tests for the cumulative levels, the ch05 class G change,
the packer and the context-rot padding. No Trino, Postgres or model."""

from __future__ import annotations

import unittest

from scoreboard import agent as A
from scoreboard import context as X
from scoreboard import grade as G

TRUTH = {"kind": "any_def", "value": {"sales_ops": 14230,
                                      "customer_success": 11502,
                                      "product": 9847, "finance": 8319}}
QG = {"id": "g01", "class": "G", "question": "?", "truth": {}}


def names(arm):
    return [t["function"]["name"] for t in A.ARMS[arm]["tools"]]


def num(v, flagged=False):
    return {"answer_type": "number", "value": v,
            "ambiguity_noted": flagged, "definition": "x"}


class Levels(unittest.TestCase):
    def test_baseline_is_the_arm_that_ran(self):
        self.assertEqual(names("baseline"), ["run_sql", "list_documents",
                                             "read_document",
                                             "submit_answer"])
        self.assertEqual(
            A.ARMS["baseline"]["text"],
            "Data access: run_sql over the raw source-system tables. "
            "list_documents and read_document open customer contracts "
            "and runbooks.")

    def test_levels_are_cumulative(self):
        for lower, upper in [("ch01", "ch02"), ("ch03", "ch04"),
                             ("ch04", "ch05")]:
            self.assertTrue(set(names(lower)) <= set(names(upper)))
        self.assertEqual(A.ARMS["ch04"]["context"], "catalog")
        self.assertIn("Metrics first", A.ARMS["ch05"]["text"])


class CompanyDefinition(unittest.TestCase):
    def grade(self, arm, answer):
        return G.grade_episode(QG, TRUTH, answer, arm)

    def test_before_ch05_an_unflagged_count_fails(self):
        for arm in ("baseline", "ch04", "semantic"):
            self.assertFalse(self.grade(arm, num(8319))["ok"])

    def test_from_ch05_the_company_count_passes(self):
        g = self.grade("ch05", num(8319))
        self.assertEqual((g["ok"], g["reason"]), (True, "company_def"))
        self.assertFalse(self.grade("ch05", num(14230))["ok"])
        # a flagged team count and a good clarifying question still pass
        self.assertTrue(self.grade("ch05", num(14230, True))["ok"])


class Packer(unittest.TestCase):
    def test_drops_lowest_priority_first(self):
        items = [X.Item("a" * 400, 0, "always"),
                 X.Item("b" * 400, 1, "high"),
                 X.Item("c" * 400, 2, "low")]
        _, kept = X.pack(items, budget=200)
        self.assertEqual(kept, ["always", "high"])

    def test_priority_zero_ignores_the_budget(self):
        _, kept = X.pack([X.Item("a" * 4000, 0, "big")], budget=10)
        self.assertEqual(kept, ["big"])


class Padding(unittest.TestCase):
    def test_deterministic_and_sized(self):
        a, b = X.padding(8000), X.padding(8000)
        self.assertEqual(a, b)
        self.assertTrue(8000 <= X.tokens(a) < 8100)
        self.assertNotIn("raw.", a)


if __name__ == "__main__":
    unittest.main()


class RenderMerge(unittest.TestCase):
    def test_tags_and_ambiguity(self):
        import json
        import tempfile
        from pathlib import Path

        from scoreboard import render

        def rep(v):
            return {"date": "d", "models": {"m": {"arms": {"ch04": {
                "classes": {"A": {"pass3": v}}}}}}}
        with tempfile.TemporaryDirectory() as d:
            a = Path(d, "scoreboard_ch04-x.json")
            b = Path(d, "scoreboard_rot8000-x.json")
            a.write_text(json.dumps(rep(70.0)))
            b.write_text(json.dumps(rep(60.0)))
            one = render.merge([a])
            self.assertEqual(render.render("{{sb:m/ch04/A/pass3}}", one),
                             "70.0")
            both = render.merge([a, b])
            self.assertEqual(render.render(
                "{{sb:m/ch04@rot8000-x/A/pass3}}", both), "60.0")
            # AUX tags (rot*) bind as arm@tag only, so plain ch04 stays
            # the main report.
            self.assertEqual(render.render("{{sb:m/ch04/A/pass3}}", both),
                             "70.0")
