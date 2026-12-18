"""c01-c03, c06, c07: the Postgres walk matches Lineage; NetworkX on c01."""
from __future__ import annotations

import json
import unittest

import yaml

from ch06_graph.build import build
from ch06_graph.impact import column_hits, downstream, nx_downstream, upstream
from scoreboard import config as C
from scoreboard.context import pg
from scoreboard.lineage import Lineage


def _types(q):
    return q["truth"].get("types")


class Impact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read-only: the graph in Postgres is shared with the LLM MENTIONS
        # edges from extract.py, so the test never rebuilds it.
        man = C.DBT_DIR / "target" / "manifest.json"
        if not man.exists():
            raise unittest.SkipTest("no manifest; run dbt parse first")
        cls.m = json.loads(man.read_text())
        nodes, edges = build(cls.m)
        want = {(s, r, d) for s, r, d, _, _ in edges
                if s in nodes and d in nodes}
        with pg() as conn:
            have = set(conn.execute(
                "SELECT src, relation, dst FROM graph.edges "
                "WHERE source <> 'llm'").fetchall())
        if have != want:
            raise unittest.SkipTest(
                "graph.edges was built from another manifest; "
                "run python -m ch06_graph.build")
        cls.lin = Lineage(cls.m)
        qs = yaml.safe_load(
            (C.HERE / "questions_v2.yaml").read_text())["questions"]
        cls.c = {q["id"]: q for q in qs if q["id"].startswith("c")}

    def test_c01_downstream(self):
        t = self.c["c01"]["truth"]
        uid = self.lin._uid(t["node"])
        lin = self.lin._pick(
            self.lin._closure({uid}, "child_map"), t.get("types"))
        graph = self.lin._pick(
            {self._as_uid(x) for x in downstream(f"model.{t['node']}")},
            t.get("types"))
        nxh = self.lin._pick(
            {self._as_uid(x) for x in nx_downstream(f"model.{t['node']}")},
            t.get("types"))
        self.assertEqual(lin, graph)
        self.assertEqual(lin, nxh)

    def _as_uid(self, label: str) -> str:
        kind, name = label.split(".", 1)
        if kind == "source":
            return f"source.opspulse.raw.{name.split('.', 1)[-1]}"
        return f"{kind}.opspulse.{name.split('.')[-1]}"

    def test_c06_upstream(self):
        t = self.c["c06"]["truth"]
        uid = self.lin._uid(t["node"])
        lin = self.lin._pick(
            self.lin._closure({uid}, "parent_map"), t.get("types"))
        graph = self.lin._pick(
            {self._as_uid(x) for x in upstream(f"metric.{t['node']}")},
            t.get("types"))
        self.assertEqual(lin, graph)

    def test_column_questions(self):
        for qid in ("c02", "c03", "c07"):
            t = self.c[qid]["truth"]
            lin = self.lin._pick(
                self.lin.column_impact(t["node"], t["column"]),
                t.get("types"))
            if t["node"].startswith("raw."):
                cid = f"column.{t['node']}.{t['column']}"
            else:
                cid = f"column.{t['node']}.{t['column']}"
            graph = self.lin._pick(
                {self._as_uid(x) for x in column_hits(cid)},
                t.get("types"))
            self.assertEqual(lin, graph, qid)
