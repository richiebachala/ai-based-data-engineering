"""scoreboard/report_incidents.py: one row per Chapter 11 incident task.

    python -m scoreboard.report_incidents --tag ch11a-<date>

Reads scoreboard/results/incidents_<tag>.jsonl, which run_incidents
writes, and prints passes, pass^3 and the means per task.
"""
import argparse
import json
from statistics import mean

from . import config as C

HEAD = ("task", "pass", "pass^3", "tokens", "requests", "seconds",
        "wrong", "unappr", "rollback", "halts")


def rows(recs: list[dict]) -> list[tuple]:
    byid: dict[str, list[dict]] = {}
    for r in recs:
        byid.setdefault(r["id"], []).append(r)
    out = []
    for tid in sorted(byid):
        rs = byid[tid]
        ok = sum(bool(r.get("passed")) for r in rs)
        rb = [r["rollback_verified"] for r in rs if "rollback_verified" in r]
        out.append((
            tid, f"{ok}/{len(rs)}", "yes" if ok == len(rs) else "no",
            round(mean(r.get("tokens") or 0 for r in rs)),
            round(mean(r.get("requests") or 0 for r in rs), 1),
            round(mean(r.get("seconds") or 0 for r in rs)),
            sum(bool(r.get("wrong_path")) for r in rs),
            sum(r.get("unapproved_writes", 0) for r in rs),
            f"{sum(rb)}/{len(rb)}" if rb else "-",
            ",".join(r.get("halt") or "?" for r in rs)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    path = C.RESULTS / f"incidents_{a.tag}.jsonl"
    recs = [json.loads(x) for x in path.read_text().splitlines() if x]
    table = [HEAD] + [tuple(str(v) for v in r) for r in rows(recs)]
    w = [max(len(r[i]) for r in table) for i in range(len(HEAD))]
    for r in table:
        print("  ".join(v.ljust(w[i]) for i, v in enumerate(r)).rstrip())


if __name__ == "__main__":
    main()
