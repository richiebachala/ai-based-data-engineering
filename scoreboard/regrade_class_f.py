"""Regrade saved class F episodes after a harness fix, with no model calls.

    python -m scoreboard.regrade_class_f --tag ch09f-2026-12-20 \
      --episodes f04-20261220-115513 f04-20261220-171732

For each named episode: a worktree at the episode's own base commit, the
current harness files listed in FIXED on top, then the agent's saved
patch; verify and the grade run as in run_class_f. Writes every record of
the tag to episodes_<tag>.regrade.jsonl, the regraded ones replaced and
marked, and leaves the original file alone.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from . import config as C
from . import run_class_f as R
from .grade import compute_truth, grade_episode

FIXED = ["ch09_coding_agents/anti_patterns.py", "opspulse_dbt/profiles.yml"]
STALE = {"f04": "analytics_agent.int_telemetry_null_share"}


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=str(cwd), text=True,
                          capture_output=True, check=True).stdout


def regrade(rec: dict, q: dict, listings: Path, tmp: Path) -> dict:
    name = rec["worktree"].split("/")[-1]
    base = (listings / "agent" / name / "base").read_text().strip()
    pdir = listings / "sandbox" / "patches" / name
    patches = sorted(pdir.glob("*.patch"))
    if q["id"] in STALE:  # a view left by an earlier build must not grade
        R.trino_one(f"DROP VIEW IF EXISTS {STALE[q['id']]}")
    work = tmp / name
    git("worktree", "add", "-q", "--detach", str(work), base, cwd=C.CODE)
    try:
        for f in FIXED:
            shutil.copy(C.CODE / f, work / f)
        git("-c", "user.email=harness@opspulse.example", "-c",
            "user.name=harness", "commit", "-qam", "harness: fixes",
            cwd=work)
        start = git("rev-parse", "HEAD", cwd=work).strip()
        (work / ".agent").mkdir(exist_ok=True)
        (work / ".agent" / "base").write_text(start)
        for p in patches:
            git("-c", "user.email=agent@opspulse.example", "-c",
                "user.name=agent", "am", "-q", str(p), cwd=work)
        env = {**os.environ, "PYTHONPATH": str(work),
               "OPSPULSE_RAW_SCHEMA": "raw",
               "PATH": f"{C.CODE}/.venv/bin:{C.CODE}/.venv-dbt/bin:"
                       + os.environ.get("PATH", "")}
        flag = ["--require-change"] if q["truth"].get("require_change") \
            else []
        v = subprocess.run(
            [str(C.CODE / ".venv" / "bin" / "python"), "-m",
             "ch09_coding_agents.verify", *flag],
            cwd=str(work), capture_output=True, text=True, env=env)
        verify = ((v.stdout or v.stderr or "").strip()
                  or f"exit {v.returncode}")
        files = R.changed_files(work, start)
        checks = R.fill_checks(q, work, files, verify)
    finally:
        git("worktree", "remove", "--force", str(work), cwd=C.CODE)
    answer = {**(rec.get("answer") or {}), **checks}
    g = grade_episode(q, rec["truth"], answer, rec["arm"],
                      rec.get("trajectory"))
    return {**rec, "answer": answer, "verify": verify[:1500],
            "pass": g["ok"], "reason": g["reason"],
            "answer_ok": g["answer_ok"], "path_ok": g["path_ok"],
            "regraded": {"fixed": FIXED, "was": [rec["pass"],
                                                 rec["reason"]]}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tag", required=True)
    ap.add_argument("--episodes", nargs="+", required=True)
    ap.add_argument("--questions", default=str(C.HERE / "tasks_f.yaml"))
    args = ap.parse_args()
    qs = {q["id"]: q for q in yaml.safe_load(
        Path(args.questions).read_text())["questions"]}
    src = C.RESULTS / f"episodes_{args.tag}.jsonl"
    listings = C.RESULTS / f"listings_{args.tag}"
    recs = [json.loads(line) for line in src.open()]
    with tempfile.TemporaryDirectory(prefix="regrade-") as d:
        for i, rec in enumerate(recs):
            name = rec["worktree"].split("/")[-1]
            if name not in args.episodes:
                continue
            q = qs[rec["qid"]]
            assert compute_truth(q) == rec["truth"], "truth moved"
            recs[i] = new = regrade(rec, q, listings, Path(d))
            print(f"{name} {rec['arm']:10s} r{rec['run']} "
                  f"{rec['reason']} -> {new['reason']} | "
                  f"{new['verify'].splitlines()[0][:70]}", flush=True)
    out = C.RESULTS / f"episodes_{args.tag}.regrade.jsonl"
    with out.open("w") as f:
        for rec in recs:
            f.write(json.dumps(rec, default=str) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
