"""dbt-manifest lineage: one implementation for truths and the agent tool.

Node names: a model, semantic model, metric or exposure name, or
``raw.<table>`` for a source. Labels are ``<resource_type>.<name>``.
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
        for kind in ("model", "metric", "semantic_model", "exposure"):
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

    @staticmethod
    def _data_uid(uid: str) -> bool:
        # tests are checks on a data product, not the product. exposures
        # are: they are how a report shows up in get_lineage. class C
        # questions that do not want them pass types= in the truth.
        return not uid.startswith("test.")

    def _pick(self, uids, types) -> list[str]:
        out = {self._label(u) for u in uids if self._data_uid(u)}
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
            for child in self.m["child_map"].get(uid, []):
                if not self._data_uid(child):
                    continue
                code = self.m["nodes"][child].get("raw_code") or ""
                if word.search(code):
                    down = {c for c in self._closure({child}, "child_map")
                            if self._data_uid(c)}
                    hit |= {child} | down
            return hit
        self._column_walk(uid, word, column, hit, set())
        return hit

    def _column_walk(self, uid: str, word, column: str, hit: set[str],
                     seen: set[str]) -> None:
        if uid in seen:
            return
        seen.add(uid)
        for child in self.m["child_map"].get(uid, []):
            if not self._data_uid(child):
                continue
            if child in self.m.get("semantic_models", {}):
                sm = self.m["semantic_models"][child]
                names = {
                    e["name"]
                    for e in self._elements(sm)
                    if (e.get("expr") or e["name"]) == column
                }
                if not names:
                    continue
                hit.add(child)
                for met in self.m["child_map"].get(child, []):
                    if not self._data_uid(met) or met not in self.m.get(
                            "metrics", {}):
                        continue
                    if self._metric_uses(
                            self.m["metrics"][met], sm, names, column):
                        hit.add(met)
                continue
            node = self.m.get("nodes", {}).get(child)
            if node is None:
                continue
            if word.search(node.get("raw_code") or ""):
                hit.add(child)
                self._column_walk(child, word, column, hit, seen)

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
