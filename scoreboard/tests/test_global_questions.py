"""The Chapter 6 global questions are class X key-facts questions."""

from __future__ import annotations

import importlib
import unittest
from pathlib import Path

import yaml

from scoreboard import grade as G

importlib.import_module("scoreboard.explain")  # registers key_facts

QS = {q["id"]: q for q in yaml.safe_load(
    (Path(__file__).parents[1] / "questions_global.yaml").read_text()
)["questions"]}


def grade(qid, text):
    q = QS[qid]
    return G.grade_episode(q, G.compute_truth(q), {
        "answer_type": "text", "text": text, "definition": ""})


class GlobalQuestions(unittest.TestCase):
    def test_two_class_x(self):
        self.assertEqual(sorted(QS), ["g01", "g02"])
        self.assertTrue(all(q["class"] == "X" for q in QS.values()))

    def test_full_answer_passes(self):
        g = grade("g01", "About 4% of telemetry events have no timestamp; "
                  "product analytics ignores them; see the runbook.")
        self.assertEqual(g["reason"], "ok")

    def test_one_metric_is_not_five(self):
        g = grade("g02", "orders, telemetry, tickets, "
                  "active_customers_customer_success")
        self.assertNotEqual(g["reason"], "ok")
