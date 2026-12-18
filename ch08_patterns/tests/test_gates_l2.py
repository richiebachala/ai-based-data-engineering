"""L2 is written and locked: no class F yet."""
from __future__ import annotations

import unittest

from scoreboard import gates as GT
from scoreboard.agent import ARMS


class L2(unittest.TestCase):
    def test_unmet_without_class_f(self):
        qs = [{"id": "a01", "class": "A", "truth": {"kind": "number"}}]
        unmet = GT._level_unmet(GT.LEVELS["L2"], "ch07", [], qs)
        self.assertTrue(any("no class F" in u for u in unmet))

    def test_ch08_inherits_mcp(self):
        self.assertEqual(GT._arm_transport("ch07"), "mcp")
        self.assertEqual(GT._arm_transport("ch08_selfcorrect"), "mcp")
        self.assertEqual(GT._arm_transport("ch08_vote5"), "mcp")
        self.assertIn("ch08_vote5", ARMS)
        self.assertEqual(ARMS["ch08_vote5"]["classes"], ["A", "G"])
        self.assertEqual(ARMS["ch08_vote5"]["strategy"]["kind"], "vote")


if __name__ == "__main__":
    unittest.main()
