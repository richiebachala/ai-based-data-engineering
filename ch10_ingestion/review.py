"""ch10_ingestion/review.py: a person settles a quarantined contract.

    python -m ch10_ingestion.review CT-07354             # show the dispute
    python -m ch10_ingestion.review CT-07354 --take table --by "J. Doe"
Shows each disputed field with the clause sentence that mentions it.
With --take, the chosen value fills the field, `Contract` validates the
row, it is appended to ingest.contracts, and the queue rows are marked
resolved with the reviewer's name.
"""
import argparse
import datetime as dt
import json
import re

import pyarrow as pa

from ch10_ingestion.extract import read_terms
from ch10_ingestion.load_contracts import CONTRACTS, PARSED, QUEUE
from setup.opspulse_generator import _iceberg_catalog

WORDS = {"sla_response_hours": "hours", "uptime_pct": "uptime",
         "renewal_date": "term ends", "notice_days": "notice"}


def evidence(clauses: str, field: str) -> str:
    for sentence in re.split(r"(?<=\.)\s+|\n", clauses):
        if WORDS[field] in sentence:
            return sentence.strip()
    return "(no clause mentions it)"


def main(cid: str, take: str | None, by: str | None) -> None:
    catalog = _iceberg_catalog()
    queue = catalog.load_table("ingest.review_queue")
    rows = queue.scan().to_arrow().to_pylist()
    mine = [r for r in rows if r["contract_id"] == cid
            and r["resolved_by"] is None]
    parsed = json.loads((PARSED / f"{cid}.json").read_text())
    for r in mine:
        print(f"{cid} {r['field']}: table {r['table_value']}, "
              f"clause {r['clause_value']}")
        print(f"  clause text: {evidence(parsed['clauses'], r['field'])}")
    if not take or not mine:
        return
    row = read_terms(parsed["tables"])          # validated by Contract
    if take == "clause":
        for r in mine:
            row[r["field"]] = r["clause_value"]
        row = read_terms([{"rows": [
            {"Field": k, "Value": v} for k, v in _labels(row).items()]}])
    t = parsed["tables"][0]
    row.update(source_page=t["page"], source_bbox=t["bbox"],
               renewal_date=dt.date.fromisoformat(row["renewal_date"]))
    catalog.load_table("ingest.contracts").append(
        pa.Table.from_pylist([row], schema=CONTRACTS))
    for r in rows:
        if r in mine:
            r.update(resolved_by=by, resolution=f"took the {take} value")
    queue.overwrite(pa.Table.from_pylist(rows, schema=QUEUE))
    print(f"{cid}: accepted with the {take} value, resolved by {by}")


def _labels(row: dict) -> dict:
    from ch10_ingestion.extract import LABELS
    out = {label: str(row[f]) for label, f in LABELS.items()}
    out["Uptime commitment"] += "%"
    out["Auto-renew"] = "Yes" if row["auto_renew"] else "No"
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("contract_id")
    ap.add_argument("--take", choices=["table", "clause"])
    ap.add_argument("--by", help="the reviewer's name (needed with --take)")
    a = ap.parse_args()
    if a.take and not a.by:
        ap.error("--take needs --by: a resolution has a name on it")
    main(a.contract_id, a.take, a.by)
