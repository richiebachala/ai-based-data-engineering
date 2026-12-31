"""unsupported_edges: a copied walk is fine; an invented edge is not."""
from __future__ import annotations

import unittest

import psycopg

from ch06_graph.check_edges import score_extraction, unsupported_edges
from scoreboard import config as C

WALKED = [
    "metric.active_customers_finance -BUILT_FROM-> "
    "semantic_model.orders",
]


def graph_up() -> bool:
    try:
        with psycopg.connect(C.PG_DSN, connect_timeout=2) as conn:
            conn.execute("SELECT 1 FROM graph.edges LIMIT 1")
        return True
    except psycopg.Error:
        return False


@unittest.skipUnless(graph_up(), "needs graph.edges in Postgres")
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


class ScoreExtraction(unittest.TestCase):
    TRUE = {("a", "b"), ("c", "b")}

    def test_true_pair_and_invented_pair(self):
        llm = {("doc", "a"), ("doc", "b"), ("doc", "z")}
        got = score_extraction(llm, self.TRUE, {"doc": {"a", "b", "c"}})
        # pairs a-b (true), a-z and b-z (invented); b-c was missed
        self.assertEqual(got, {"precision": 0.333, "recall": 0.5,
                               "pairs": 3, "expected": 2})

    def test_nothing_extracted(self):
        got = score_extraction(set(), self.TRUE, {})
        self.assertEqual(got["precision"], 0.0)
        self.assertEqual(got["recall"], 0.0)
