"""dbt-manifest lineage: one implementation for truths and the agent tool.

Node names: a model, semantic model or metric name, or ``raw.<table>``
for a source. Labels are ``<resource_type>.<name>``.
"""

from __future__ import annotations

import json
import re


class Lineage:
    def __init__(self, manifest: dict):
        self.m = manifest

    def _uid(self, name: str) -> str:
        if name.startswith("raw."):
            return f"source.opspulse.raw.{name[4:]}"
        for kind in ("model", "metric", "semantic_model"):
            uid = f"{kind}.opspulse.{name}"
            if uid in self.m["child_map"]:
                return uid
        raise KeyError(name)

    @staticmethod
    def _label(uid: str) -> str:
        kind, _, rest = uid.split(".", 2)
        return f"{kind}.{rest.split('.')[-1]}"

    def _closure(self, start: set[str], graph: str) -> set[str]:
        seen, todo = set(), list(start)
        while todo:
            for nxt in self.m[graph].get(todo.pop(), []):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    def _pick(self, uids, types) -> list[str]:
        # dbt tests aren't data products: leave them out of lineage
        out = {self._label(u) for u in uids if not u.startswith("test.")}
        if types:
            out = {x for x in out if x.split(".")[0] in types}
        return sorted(out)

    def _elements(self, sm: dict):
        for key in ("entities", "dimensions", "measures"):
            yield from sm.get(key, [])

    def column_impact(self, node: str, column: str) -> set[str]:
        uid, word = self._uid(node), re.compile(rf"\b{column}\b")
        hit: set[str] = set()
        if uid.startswith("source."):
            for child in self.m["child_map"][uid]:
                code = self.m["nodes"][child]["raw_code"]
                if word.search(code):
                    hit |= {child} | self._closure({child}, "child_map")
            return hit
        for child in self.m["child_map"][uid]:
            sm = self.m["semantic_models"][child]
            names = {
                e["name"]
                for e in self._elements(sm)
                if (e.get("expr") or e["name"]) == column
            }
            if not names:
                continue
            hit.add(child)
            for met in self.m["child_map"][child]:
                metric = self.m["metrics"][met]
                if self._metric_uses(metric, sm, names, column):
                    hit.add(met)
        return hit

    def _metric_uses(self, metric, sm, names, column) -> bool:
        blob = json.dumps(metric.get("filter") or "")
        if any(re.search(rf"__{n}\b", blob) for n in names):
            return True
        measure = metric["type_params"]["measure"]["name"]
        for ms in sm.get("measures", []):
            expr = ms.get("expr") or ms["name"]
            if ms["name"] == measure and expr == column:
                return True
        return False

    def related(self, node: str, direction: str) -> list[str]:
        graph = "child_map" if direction == "downstream" else "parent_map"
        return self._pick(self._closure({self._uid(node)}, graph), None)
