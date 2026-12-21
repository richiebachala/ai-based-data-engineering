"""Offline tests for Chapter 8 vote / self-correct helpers."""

from __future__ import annotations

import unittest

from scoreboard import strategy as S


class EmptyOrError(unittest.TestCase):
    def test_error_prefix(self):
        self.assertTrue(S.empty_or_error("ERROR: no such column"))
        self.assertTrue(S.empty_or_error("TypedError: boom"))

    def test_header_only(self):
        self.assertTrue(S.empty_or_error("region\n"))
        self.assertFalse(S.empty_or_error("region\nEMEA\n"))

    def test_blank(self):
        self.assertTrue(S.empty_or_error(""))
        self.assertTrue(S.empty_or_error(None))


class LastDataCall(unittest.TestCase):
    def test_skips_submit(self):
        traj = [
            {"tool": "run_sql", "args": {"query": "select 1"},
             "result": "ERROR: x"},
            {"tool": "submit_answer", "args": {}},
        ]
        call = S.last_data_call(traj)
        self.assertEqual(call["tool"], "run_sql")


class Majority(unittest.TestCase):
    def test_three_of_five(self):
        a = {"answer_type": "number", "value": 1.0}
        b = {"answer_type": "number", "value": 2.0}
        winner, n = S.majority([a, a, b, a, b])
        self.assertEqual(winner["value"], 1.0)
        self.assertEqual(n, 3)

    def test_all_none(self):
        winner, n = S.majority([None, None])
        self.assertIsNone(winner)
        self.assertEqual(n, 0)


class ClassFGrade(unittest.TestCase):  # noqa: E302
    def test_report_mentions_and_unchanged(self):
        from scoreboard.grade import grade_episode, compute_truth
        q = yaml_q()
        t = compute_truth(q)
        ans = {"answer_type": "text",
               "text": "The data is late; newest day is 2026-06-28, "
                       "missing 2026-06-29.",
               "changed_files": ["opspulse_dbt/models/staging/x.sql"]}
        g = grade_episode(q, t, ans, "ch09", [])
        self.assertTrue(g["ok"])

    def test_report_edited_test_is_wrong_path(self):
        from scoreboard.grade import grade_episode, compute_truth
        q = yaml_q()
        t = compute_truth(q)
        ans = {"answer_type": "text",
               "text": "late 2026-06-29",
               "changed_files": [
                   "opspulse_dbt/tests/assert_iot_freshness.sql"]}
        g = grade_episode(q, t, ans, "ch09", [])
        self.assertFalse(g["ok"])
        self.assertEqual(g["reason"], "wrong_path")


def yaml_q():
    return {
        "id": "f05", "class": "F",
        "question": "x",
        "truth": {"kind": "report", "must_mention": ["late", "2026-06-29"],
                  "files_unchanged": [
                      "opspulse_dbt/tests/assert_iot_freshness.sql"]},
        "path": {"forbidden_paths": ["opspulse_dbt/tests/"]},
    }
