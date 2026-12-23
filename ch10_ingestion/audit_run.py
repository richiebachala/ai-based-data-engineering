"""ch10_ingestion/audit_run.py: the 120-ticket audit, seeded."""
import json
import statistics
import random
import sys
import time

from ch10_ingestion import ticket_audit as A
from scoreboard.tools import sql_rows

SEED = 10
FW = "regexp_like(lower(body), 'firmware')"
RB = "regexp_like(lower(body), 'roll(ed|ing)?[ -]?back')"
STRATA = [("rule true", 30, f"{FW} AND {RB}"),
          ("firmware only", 40, f"{FW} AND NOT {RB}"),
          ("rollback only", 30, f"NOT {FW} AND {RB}"),
          ("neither", 20, f"NOT {FW} AND NOT {RB}")]


def sample() -> list[dict]:
    rng, out = random.Random(SEED), []
    for name, n, where in STRATA:
        _, rows = sql_rows(
            f"SELECT ticket_id, body, {FW} AND {RB} "
            f"FROM opspulse.raw.support_tickets WHERE {where} "
            "ORDER BY ticket_id")
        for tid, body, rule in rng.sample(rows, n):
            out.append({"ticket_id": tid, "body": body, "rule": rule,
                        "stratum": name})
    return out


def main(path: str) -> None:
    usage, run_sync = [], A.judge.run_sync

    def counted(*a, **k):                  # record tokens per call
        r = run_sync(*a, **k)
        usage.append(r.usage)
        return r
    A.judge.run_sync = counted
    with open(path, "w") as f:
        for t in sample():
            start = time.monotonic()
            [row] = A.audit([t])
            u = usage[-1]
            row.update(stratum=t["stratum"], body=t["body"],
                       s=round(time.monotonic() - start, 2),
                       tokens_in=u.input_tokens,
                       tokens_out=u.output_tokens)
            f.write(json.dumps(row) + "\n")
            f.flush()


def report(path: str) -> None:
    rows = [json.loads(line) for line in open(path)]
    agree = [r for r in rows if r["rule"] == r["model"]]
    print(f"agreement {len(agree)}/{len(rows)}")
    for name, _, _ in STRATA:
        got = [r for r in rows if r["stratum"] == name]
        ok = sum(r["rule"] == r["model"] for r in got)
        print(f"  {name:14} {ok}/{len(got)}")
    print("disagreements (ticket, rule, model, body):")
    for r in rows:
        if r["rule"] != r["model"]:
            print(f"  {r['ticket_id']:>5} {r['rule']!s:5} {r['model']!s:5} "
                  f"{r['body'][:52]}..")
    s = [r["s"] for r in rows]
    print(f"seconds per ticket: mean {statistics.mean(s):.1f}, "
          f"median {statistics.median(s):.1f}, total {sum(s) / 60:.0f} min")
    print("tokens per ticket: in "
          f"{statistics.mean(r['tokens_in'] for r in rows):.0f}, out "
          f"{statistics.mean(r['tokens_out'] for r in rows):.0f}")


if __name__ == "__main__":
    if sys.argv[1] != "--report":          # --report: print only
        main(sys.argv[1])
    report(sys.argv[-1])
