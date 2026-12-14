"""Export the OpsPulse semantic layer to Apache Ossie YAML (Section 5.6).

    .venv-dbt/bin/python ch05_semantics/export_ossie.py > opspulse.ossie.yaml

Uses the converter that ships with MetricFlow 0.210+ (it still calls the
format OSI, Ossie's old name). Reads the semantic manifest that
`dbt parse` writes, so run that first.
"""

import json
import sys
from pathlib import Path

import yaml
from metricflow.converters.msi_to_osi import MSIToOSIConverter
from metricflow_semantic_interfaces.implementations.semantic_manifest \
    import PydanticSemanticManifest

path = Path("opspulse_dbt/target/semantic_manifest.json")
manifest = PydanticSemanticManifest.parse_raw(path.read_text())
result = MSIToOSIConverter().convert(manifest, osi_model_name="opspulse")

for issue in result.issues:          # what the format could not carry
    print(f"# lost: {issue.issue_type.name} {issue.element_name}",
          file=sys.stderr)
doc = json.loads(result.output.json(exclude_none=True))  # pydantic v1 API
print(yaml.safe_dump(doc, sort_keys=False, width=78))
