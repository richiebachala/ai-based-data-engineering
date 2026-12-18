"""unsupported_edges: a copied walk is fine; an invented edge is not."""
from __future__ import annotations

import unittest

from ch06_graph.check_edges import unsupported_edges

WALKED = [
    "metric.active_customers_finance -BUILT_FROM-> "
    "semantic_model.orders",
]


class CheckEdges(unittest.TestCase):
    def test_copied_walk_is_supported(self):
        ans = ("The finance metric is built from orders: "
               "metric.active_customers_finance -BUILT_FROM-> "
               "semantic_model.orders")
        self.assertEqual(unsupported_edges(ans, WALKED), [])

    def test_invented_edge_is_flagged(self):
        ans = ("metric.active_customers_finance -BUILT_FROM-> "
               "model.stg_support_tickets")
        bad = unsupported_edges(ans, WALKED)
        self.assertTrue(any("stg_support_tickets" in x for x in bad))
