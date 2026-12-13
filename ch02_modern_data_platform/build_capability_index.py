# Chapter 2: The Modern Stack — Data + AI + Control Plane
# Section: 2.3 Catalogs and lineage as context infrastructure
# Book: AI-Based Data Engineering (Packt)
#
# Mirrors the chapter listing. Run from the dbt project root after
# `dbt parse`.

"""Build docs/capabilities.yml from dbt's target/manifest.json.

Run after `dbt parse` (or any dbt command that writes target/). Capability
metadata lives in each model's `config.meta.capability`, so the index cannot
drift from the dbt project: rename or delete a model and it drops out of the
index on the next build.
"""

import json
import sys
from pathlib import Path

import yaml

REQUIRED = {"question", "freshness_sla"}

manifest = json.loads(Path("target/manifest.json").read_text())
semantic_models = {
    sm["name"] for sm in manifest.get("semantic_models", {}).values()
}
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
    sm = cap.get("semantic_model")
    if sm and sm not in semantic_models:
        errors.append(f"{node['name']}: unknown semantic_model {sm!r}")
    capabilities.append({"model": node["name"], **cap})

if errors:  # fail CI rather than publish an index an agent will trust
    sys.exit("capability index invalid:\n" + "\n".join(errors))

capabilities.sort(key=lambda c: c["model"])
Path("docs/capabilities.yml").write_text(
    yaml.safe_dump({"capabilities": capabilities}, sort_keys=False)
)
print(f"wrote {len(capabilities)} capabilities to docs/capabilities.yml")
