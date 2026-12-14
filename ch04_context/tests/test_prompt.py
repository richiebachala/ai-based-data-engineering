"""python -m unittest discover -s ch04_context/tests -t ."""

import json
import unittest

from ch04_context.prompt import FALLBACK, DataPrompt


class Render(unittest.TestCase):
    def test_parts_land_in_order(self):
        p = DataPrompt("You are the OpsPulse data agent.", "Count X.",
                       {"tables": ["raw.erp_orders"]}, "One JSON object.")
        system, user = p.messages()
        self.assertEqual(system["role"], "system")
        self.assertTrue(system["content"].endswith(FALLBACK))
        body = user["content"]
        self.assertLess(body.index("Task:"), body.index("Context:"))
        self.assertLess(body.index("Context:"),
                        body.index("Output format:"))
        ctx = body.split("Context:\n")[1].split("\n\nOutput")[0]
        self.assertEqual(json.loads(ctx), {"tables": ["raw.erp_orders"]})


if __name__ == "__main__":
    unittest.main()
