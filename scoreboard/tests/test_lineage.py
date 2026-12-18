"""Offline tests for scoreboard.lineage.Lineage (no dbt, Trino, or model)."""

from __future__ import annotations

import unittest

from scoreboard.lineage import Lineage

# stg has a semantic-model child and a mart child. The exposure hangs
# off the metric (the CFO report) and also off stg, the way dbt puts
# depends_on into child_map.
MANIFEST = {
    "child_map": {
        "source.opspulse.raw.erp_customers": [
            "model.opspulse.stg_erp_customers",
        ],
        "model.opspulse.stg_erp_customers": [
            "semantic_model.opspulse.customers",
            "model.opspulse.dim_customers",
            "exposure.opspulse.executive_review",
            "test.opspulse.not_null_stg_erp_customers_region",
        ],
        "model.opspulse.dim_customers": [],
        "semantic_model.opspulse.customers": [
            "metric.opspulse.active_customers",
        ],
        "metric.opspulse.active_customers": [
            "exposure.opspulse.executive_review",
        ],
        "exposure.opspulse.executive_review": [],
    },
    "parent_map": {
        "model.opspulse.stg_erp_customers": [
            "source.opspulse.raw.erp_customers",
        ],
        "model.opspulse.dim_customers": [
            "model.opspulse.stg_erp_customers",
        ],
        "semantic_model.opspulse.customers": [
            "model.opspulse.stg_erp_customers",
        ],
        "metric.opspulse.active_customers": [
            "semantic_model.opspulse.customers",
        ],
        "exposure.opspulse.executive_review": [
            "model.opspulse.stg_erp_customers",
            "metric.opspulse.active_customers",
        ],
    },
    "nodes": {
        "model.opspulse.stg_erp_customers": {
            "raw_code": "select customer_id, region from source",
        },
        "model.opspulse.dim_customers": {
            "raw_code": "select customer_id, region from "
                        "{{ ref('stg_erp_customers') }}",
        },
    },
    "semantic_models": {
        "semantic_model.opspulse.customers": {
            "entities": [],
            "dimensions": [{"name": "region", "expr": "region"}],
            "measures": [{"name": "customers", "expr": "customer_id"}],
        },
    },
    "metrics": {
        "metric.opspulse.active_customers": {
            "filter": None,
            "type_params": {"measure": {"name": "customers"}},
        },
    },
}


class LineageTests(unittest.TestCase):
    def setUp(self):
        self.lin = Lineage(MANIFEST)

    def test_column_impact_on_model_with_mart_child(self):
        hit = self.lin.column_impact("stg_erp_customers", "region")
        labels = self.lin._pick(hit, None)
        self.assertIn("semantic_model.customers", labels)
        self.assertIn("model.dim_customers", labels)

    def test_related_downstream_includes_exposures(self):
        down = self.lin.related("stg_erp_customers", "downstream")
        self.assertIn("exposure.executive_review", down)
        self.assertIn("model.dim_customers", down)
        self.assertIn("semantic_model.customers", down)

    def test_metric_downstream_names_the_report(self):
        down = self.lin.related("active_customers", "downstream")
        self.assertEqual(down, ["exposure.executive_review"])

    def test_types_filter_hides_exposures(self):
        uids = self.lin._closure(
            {self.lin._uid("stg_erp_customers")}, "child_map")
        labels = self.lin._pick(uids, ["model", "semantic_model", "metric"])
        self.assertNotIn("exposure.executive_review", labels)
        self.assertIn("model.dim_customers", labels)

    def test_source_column_still_closes_over_stg(self):
        hit = self.lin.column_impact("raw.erp_customers", "region")
        labels = self.lin._pick(hit, None)
        self.assertIn("model.stg_erp_customers", labels)
        typed = self.lin._pick(hit, ["model", "semantic_model", "metric"])
        self.assertNotIn("exposure.executive_review", typed)
