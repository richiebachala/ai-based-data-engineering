"""ch10_ingestion/report.py: is the extraction right, against the truth?

    python -m ch10_ingestion.report --runs 3 --out report.jsonl
Decides every parsed contract `runs` times and grades the accepted rows
field by field against contracts_manifest.csv. The planted pair is
expected in quarantine; accepting either one counts as accepted-and-wrong.
"""
import argparse
import csv
import json
import statistics
import time
from pathlib import Path

from ch10_ingestion import extract as X

GEN = Path("setup/generated")
FIELDS = ["sla_response_hours", "uptime_pct", "renewal_date",
          "notice_days"]


def truth() -> tuple[dict, set]:
    with open(GEN / "contracts_manifest.csv") as f:
        man = {r["contract_id"]: r for r in csv.DictReader(f)}
    with open(GEN / "contracts_planted.csv") as f:
        planted = {r["contract_id"] for r in csv.DictReader(f)}
    return man, planted


def wrong(row: dict, want: dict) -> list[str]:
    return [k for k in X.LABELS.values()
            if str(row[k]).lower() != str(want[k]).lower()
            and not (k == "uptime_pct"
                     and float(row[k]) == float(want[k]))]


def run(runs: int, out: Path) -> list[dict]:
    man, planted = truth()
    recs = []
    with out.open("w") as f:
        for n in range(runs):
            for path in sorted((GEN / "contracts_parsed").glob("*.json")):
                parsed = json.loads(path.read_text())
                start = time.monotonic()
                verdict, detail = X.decide(parsed)
                rec = {"run": n, "contract_id": path.stem,
                       "planted": path.stem in planted,
                       "verdict": verdict, "detail": detail,
                       "docling_s": parsed["seconds"],
                       "decide_s": round(time.monotonic() - start, 2)}
                if verdict == "accept":
                    rec["wrong"] = (["planted"] if rec["planted"] else
                                    wrong(detail["row"], man[path.stem]))
                recs.append(rec)
                f.write(json.dumps(rec, default=str) + "\n")
                f.flush()
    return recs


def report(recs: list[dict]) -> None:
    real = [r for r in recs if not r["planted"]]
    acc = [r for r in recs if r["verdict"] == "accept"]
    print(f"decisions {len(recs)} ({len(recs) // 18} runs x 18)")
    print(f"accepted {len(acc)}, quarantined {len(recs) - len(acc)}")
    print("accepted-and-wrong", sum(bool(r["wrong"]) for r in acc))
    pq = [r for r in recs if r["planted"] and r["verdict"] != "accept"]
    print(f"planted pair quarantined {len(pq)}/"
          f"{sum(r['planted'] for r in recs)}")
    rq = [r for r in real if r["verdict"] != "accept"]
    for r in rq:
        print(f"  real in quarantine: run {r['run']} {r['contract_id']} "
              f"{r['detail'].get('disagree') or r['detail']}")
    print("reader two (Gemma) on the 16 real contracts, per field:")
    for k in FIELDS:
        got = [r["detail"]["state"][k] for r in real
               if "state" in r["detail"]]
        print(f"  {k:19} agree {got.count('agree'):2} "
              f"not_found {got.count('not_found'):2} "
              f"conflicting {got.count('conflicting'):2}")
    d = [r["decide_s"] for r in recs]
    print(f"seconds per contract: Docling "
          f"{statistics.median(r['docling_s'] for r in recs):.1f} "
          f"(median), readers {statistics.mean(d):.1f} (mean)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", default="report.jsonl")
    ap.add_argument("--report", action="store_true",
                    help="print the report for an existing --out file")
    a = ap.parse_args()
    recs = ([json.loads(x) for x in open(a.out)] if a.report
            else run(a.runs, Path(a.out)))
    report(recs)
