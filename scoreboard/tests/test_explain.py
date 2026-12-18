"""Offline tests for the class X key-facts grader."""

from __future__ import annotations

import unittest
import importlib
from pathlib import Path

import yaml

from scoreboard import grade as G

importlib.import_module("scoreboard.explain")  # registers key_facts

QS = {q["id"]: q for q in yaml.safe_load(
    (Path(__file__).parents[1] / "questions_explain.yaml").read_text()
)["questions"]}


def grade(qid, text):
    q = QS[qid]
    truth = G.compute_truth(q)
    return G.grade_episode(q, truth, {"answer_type": "text", "text": text,
                                      "definition": ""})


class KeyFacts(unittest.TestCase):
    def test_five_questions_class_x(self):
        self.assertEqual(sorted(QS), ["x01", "x02", "x03", "x04", "x05"])
        self.assertTrue(all(q["class"] == "X" and q["rubric"]
                            for q in QS.values()))

    def test_all_four_definitions_pass(self):
        g = grade("x01", "Sales ops counts any order in 90 days, finance "
                  "only PAID orders, product analytics device telemetry "
                  "and customer success support tickets.")
        self.assertEqual(g["reason"], "ok")

    def test_missing_facts_are_counted(self):
        g = grade("x01", "Finance only counts paid orders.")
        self.assertEqual(g["reason"], "missing_3_of_4")
        self.assertEqual(grade("x04", "About 4% have a null timestamp.")
                         ["reason"], "ok")


if __name__ == "__main__":
    unittest.main()
