"""ch10_ingestion/load_contracts.py: accepted rows and the review queue.

    python -m ch10_ingestion.load_contracts
Reads the parsed contracts, decides each one (Listing 10-9), replaces
ingest.contracts and ingest.review_queue, and emits one lineage event.
"""
import json
from pathlib import Path

import pyarrow as pa

from ch10_ingestion.extract import decide
from ch10_ingestion.lineage import emit
from setup.opspulse_generator import _iceberg_catalog

PARSED = Path("setup/generated/contracts_parsed")

CONTRACTS = pa.schema([
    ("contract_id", pa.string()), ("customer_id", pa.int64()),
    ("service_tier", pa.string()), ("sla_response_hours", pa.int64()),
    ("uptime_pct", pa.float64()), ("renewal_date", pa.date32()),
    ("annual_fee_usd", pa.int64()), ("auto_renew", pa.bool_()),
    ("notice_days", pa.int64()), ("source_page", pa.int64()),
    ("source_bbox", pa.list_(pa.float64()))])
QUEUE = pa.schema([
    ("contract_id", pa.string()), ("source_page", pa.int64()),
    ("source_bbox", pa.list_(pa.float64())), ("field", pa.string()),
    ("table_value", pa.string()), ("clause_value", pa.string()),
    ("reason", pa.string()), ("resolved_by", pa.string()),
    ("resolution", pa.string())])


def _replace(catalog, name: str, rows: list[dict], schema: pa.Schema):
    data = pa.Table.from_pylist(rows, schema=schema)
    if catalog.table_exists(name):
        catalog.drop_table(name)
    catalog.create_table(name, schema=schema).append(data)


def main() -> dict:
    accepted, queue = [], []
    for path in sorted(PARSED.glob("CT-*.json")):
        parsed = json.loads(path.read_text())
        where = {"source_page": parsed["tables"][0]["page"],
                 "source_bbox": parsed["tables"][0]["bbox"]} \
            if parsed["tables"] else {"source_page": None,
                                      "source_bbox": None}
        verdict, detail = decide(parsed)
        if verdict == "accept":
            accepted.append({**detail["row"], **where})
            continue
        cid = path.stem
        for field, (t, c) in (detail.get("disagree") or {}).items():
            queue.append({"contract_id": cid, **where, "field": field,
                          "table_value": str(t), "clause_value": str(c),
                          "reason": "readers disagree"})
        if "invalid" in detail:
            queue.append({"contract_id": cid, **where, "field": None,
                          "table_value": None, "clause_value": None,
                          "reason": detail["invalid"]})
    for r in accepted:
        r["renewal_date"] = __import__("datetime").date.fromisoformat(
            r["renewal_date"])
    catalog = _iceberg_catalog()
    catalog.create_namespace_if_not_exists("ingest")
    _replace(catalog, "ingest.contracts", accepted, CONTRACTS)
    _replace(catalog, "ingest.review_queue", queue, QUEUE)
    emit()
    out = {"accepted": len(accepted),
           "quarantined": sorted({q["contract_id"] for q in queue})}
    print(out)
    return out


if __name__ == "__main__":
    main()
