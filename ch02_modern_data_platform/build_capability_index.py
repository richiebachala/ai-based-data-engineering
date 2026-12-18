"""Build docs/capabilities.yml from dbt's target/manifest.json.

Run after `dbt parse` (or any dbt command that writes target/).
Capability metadata lives in each model's `config.meta.capability`, so
the index cannot drift from the dbt project: rename or delete a model
and it drops out of the index on the next build.
"""

import json
import sys
from pathlib import Path

import yaml

REQUIRED = {"question", "freshness_sla"}

manifest = json.loads(Path("target/manifest.json").read_text())
metrics = {m["name"] for m in manifest.get("metrics", {}).values()}
capabilities, errors = [], []

for node in manifest["nodes"].values():
    if node["resource_type"] != "model":
        continue
    meta = node.get("config", {}).get("meta") or node.get("meta") or {}
    cap = meta.get("capability")
    if not cap:
        continue
    if missing := REQUIRED - cap.keys():
        errors.append(f"{node['name']}: missing {sorted(missing)}")
    for name in cap.get("metrics", []):
        if name not in metrics:
            errors.append(f"{node['name']}: unknown metric {name!r}")
    capabilities.append(
        {"model": node["name"], "owner": meta.get("owner"), **cap})

if errors:  # fail CI rather than publish an index an agent will trust
    sys.exit("capability index invalid:\n" + "\n".join(errors))

capabilities.sort(key=lambda c: c["model"])
Path("docs").mkdir(exist_ok=True)
Path("docs/capabilities.yml").write_text(
    yaml.safe_dump({"capabilities": capabilities}, sort_keys=False)
)
print(f"wrote {len(capabilities)} capabilities to docs/capabilities.yml")
