"""Run the scoreboard: a fixed agent against the platform.

    python -m scoreboard.run                      # full run, resumes
    python -m scoreboard.run --only v01 v06 --runs 1 --arms semantic
    SB_BASE_URL=https://host/v1 SB_API_KEY=... python -m scoreboard.run \
        --models my-model

    python -m scoreboard.run --questions scoreboard/questions_v2.yaml \
        --truths-only [--json truths.json]    # compute truths, no model

Episodes stream to results/episodes_<tag>.jsonl, one JSON line each. An
interrupted run resumes where it stopped: finished (model, arm,
question, run) tuples are skipped. report.py turns the file into the
scoreboard JSON.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
from pathlib import Path

import yaml

from . import config as C
from .agent import ARMS, make_client, run_episode as run_episode_openai
from .grade import compute_truth, grade_episode
from .tools import table_listing


def load_questions(path: Path, only: list[str] | None = None) -> list[dict]:
    qs = yaml.safe_load(path.read_text())["questions"]
    return [q for q in qs if not only or q["id"] in only]


def collect_settings(model: str) -> dict:
    """What the run depended on. Ollama details are best effort."""
    def sh(*cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=20).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    def env(k):
        return sh("launchctl", "getenv", k) or os.getenv(k)
    show = sh("ollama", "show", model)
    return {"model": model, "base_url": C.BASE_URL,
            "ollama": sh("ollama", "--version") or None,
            "context_length": env("OLLAMA_CONTEXT_LENGTH"),
            "kv_cache_type": env("OLLAMA_KV_CACHE_TYPE"),
            "flash_attention": env("OLLAMA_FLASH_ATTENTION"),
            "quantization": next((ln.split()[-1] for ln in show.splitlines()
                                  if "quantization" in ln), None),
            "temperature": "model default",
            "max_output_tokens": C.MAX_OUTPUT_TOKENS,
            "request_timeout_s": C.REQUEST_TIMEOUT,
            "episode_budget_s": C.EPISODE_BUDGET,
            "trino_timeout": C.TRINO_TIMEOUT,
            "max_turns": C.MAX_TURNS}


def load_done(path: Path) -> set[tuple]:
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            done.add((r["model"], r["arm"], r["qid"], r["run"]))
    return done


def truths_only(args) -> int:
    """Print every question's truth through the registry; 1 on failure."""
    qs = load_questions(Path(args.questions), args.only)
    out, bad = {}, 0
    print(f"{'id':4} {'cls':3} {'kind':18} truth")
    for q in qs:
        try:
            out[q["id"]] = t = compute_truth(q)
            v = json.dumps(t["value"])
            print(f"{q['id']:4} {q['class']:3} {t['kind']:18} "
                  f"{v if len(v) <= 64 else v[:61] + '...'}")
        except Exception as e:  # report every failure, then exit non-zero
            bad += 1
            print(f"{q['id']:4} {q['class']:3} FAILED {e!r}")
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=2))
    print(f"\n{len(out)}/{len(qs)} truths computed")
    return 1 if bad else 0


def run(args) -> Path:
    qs = load_questions(Path(args.questions), args.only)
    truths = {q["id"]: compute_truth(q) for q in qs}
    tables = table_listing()
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    out = C.RESULTS / f"episodes_{args.tag}.jsonl"
    done = load_done(out)
    client = make_client(args.base_url, args.api_key)
    for model in args.models:
        conf = collect_settings(model)
        for run_no in range(args.runs):
            for arm in args.arms:
                want = ARMS.get(arm, {}).get("classes")
                arm_qs = [q for q in qs if not want or q["class"] in want]
                for q in arm_qs:
                    if (model, arm, q["id"], run_no) in done:
                        continue
                    try:
                        if args.agent == "pydantic":
                            from ch07_mcp.agent import run_scoreboard_episode
                            ep = run_scoreboard_episode(
                                model, arm, q["question"], tables)
                        else:
                            ep = run_episode_openai(
                                client, model, arm, q["question"],
                                tables, q.get("max_turns"))
                    except Exception as e:  # record, keep the run going
                        ep = {"answer": None, "trajectory": [],
                              "usage": {}, "nudges": 0, "seconds": 0,
                              "stopped": "error", "error": str(e)[:500]}
                    g = grade_episode(q, truths[q["id"]], ep["answer"],
                                      arm, ep["trajectory"])
                    rec = {"model": model, "arm": arm, "qid": q["id"],
                           "class": q["class"], "run": run_no,
                           "pass": g["ok"], "reason": g["reason"],
                           "answer_ok": g["answer_ok"],
                           "path_ok": g["path_ok"],
                           "truth": truths[q["id"]], "settings": conf,
                           **ep}
                    with out.open("a") as f:
                        f.write(json.dumps(rec, default=str) + "\n")
                    print(f"{model:12s} {arm:8s} r{run_no} {q['id']} "
                          f"{'PASS' if g['ok'] else 'fail'} "
                          f"{g['reason']:22s} {ep['seconds']:5.1f}s",
                          flush=True)
    return out


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--models", nargs="+", default=C.MODELS)
    ap.add_argument("--arms", nargs="+", default=C.ARMS,
                    choices=sorted(ARMS))
    ap.add_argument("--runs", type=int, default=C.RUNS)
    ap.add_argument("--only", nargs="*", help="question ids to run")
    ap.add_argument("--questions", default=str(C.QUESTIONS))
    ap.add_argument("--base-url", default=C.BASE_URL)
    ap.add_argument("--api-key", default=C.API_KEY)
    ap.add_argument("--truths-only", action="store_true",
                    help="compute and print the truths, run no model")
    ap.add_argument("--json", help="with --truths-only: write {id: truth}")
    ap.add_argument("--tag", default=datetime.date.today().isoformat(),
                    help="names the episodes file; reuse it to resume")
    ap.add_argument("--agent", choices=["openai", "pydantic"],
                    default="openai",
                    help="openai = hand-rolled loop; pydantic = MCP client")
    return ap


if __name__ == "__main__":
    a = parser().parse_args()
    if a.truths_only:
        raise SystemExit(truths_only(a))
    run(a)
