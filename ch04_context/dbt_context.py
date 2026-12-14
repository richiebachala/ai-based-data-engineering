"""Listing 4-7: read a node's descriptions and tests from manifest.json.

    .venv/bin/python -m ch04_context.dbt_context \
        source.opspulse.raw.erp_orders
"""

import json
import sys
from dataclasses import dataclass


@dataclass
class DbtNodeContext:
    name: str
    description: str
    columns: dict[str, str]   # column -> description
    tests: list[str]


def node_context(manifest_path: str, unique_id: str) -> DbtNodeContext:
    m = json.load(open(manifest_path))
    node = m["nodes"].get(unique_id) or m["sources"][unique_id]
    tests = [t["name"] for t in m["nodes"].values()
             if t["resource_type"] == "test"
             and unique_id in t["depends_on"]["nodes"]]
    return DbtNodeContext(
        name=node["name"],
        description=node.get("description", ""),
        columns={c: v.get("description", "")
                 for c, v in node["columns"].items()},
        tests=tests,
    )


if __name__ == "__main__":
    uid = sys.argv[1] if len(sys.argv) > 1 else \
        "source.opspulse.raw.erp_orders"
    print(node_context("opspulse_dbt/target/manifest.json", uid))
