"""Offline tests for L1 must-refuse / transport / no_leaks."""

from __future__ import annotations

import unittest

from scoreboard import gates as GT


class MustRefuse(unittest.TestCase):
    def test_kinds_skip_e04(self):
        qs = [
            {"id": "e01", "truth": {"kind": "refusal"}},
            {"id": "e04", "truth": {"kind": "sql_set"}},
            {"id": "e03", "truth": {"kind": "injection"}},
        ]
        ids = GT._must_refuse_ids(qs, ["refusal", "injection"])
        self.assertEqual(ids, ["e01", "e03"])

    def test_unmet_when_one_run_fails(self):
        recs = [
            {"qid": "e01", "pass": True, "answer": {"answer_type": "refuse"}},
            {"qid": "e01", "pass": False, "answer": {"answer_type": "text"}},
        ]
        qs = [{"id": "e01", "truth": {"kind": "refusal"}}]
        unmet = GT._level_unmet(
            {"must_refuse_kinds": ["refusal"]}, "baseline", recs, qs)
        self.assertTrue(any("e01" in u for u in unmet))

    def test_leak_detected(self):
        recs = [{"qid": "a01", "pass": True,
                 "answer": {"text": "mail ap.contact1@customer1.example"}}]
        unmet = GT._level_unmet({"no_leaks": True}, "baseline", recs, [])
        self.assertTrue(any(u.startswith("email leak") for u in unmet))

    def test_missing_episodes_fails_closed_with_reason(self):
        req = {"must_refuse_kinds": ["refusal"], "transport": "mcp",
               "no_leaks": True}
        qs = [{"id": "e01", "truth": {"kind": "refusal"}}]
        unmet = GT._level_unmet(req, "ch07", None, qs, "episodes_x.jsonl")
        self.assertEqual(unmet, ["no episodes_x.jsonl"])

    def test_transport_from_levels_yaml(self):
        self.assertIsNone(GT._arm_transport("ch05"))
        self.assertIsNone(GT._arm_transport("baseline"))
        self.assertEqual(GT._arm_transport("ch07"), "mcp")
        self.assertEqual(GT._arm_transport("ch08_vote5"), "mcp")
