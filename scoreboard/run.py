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
from . import strategy as S
from .agent import ARMS, make_client, run_episode as run_episode_openai
from .grade import compute_truth, grade_episode
from .tools import table_listing


def load_questions(path: Path, only: list[str] | None = None,
                   classes: list[str] | None = None) -> list[dict]:
    qs = yaml.safe_load(path.read_text())["questions"]
    if only:
        qs = [q for q in qs if q["id"] in only]
    if classes:
        qs = [q for q in qs if q["class"] in classes]
    return qs


def _add_usage(a: dict | None, b: dict | None) -> dict:
    keys = set(a or {}) | set(b or {})
    return {k: int((a or {}).get(k) or 0) + int((b or {}).get(k) or 0)
            for k in keys}


def _one_episode(args, client, model, arm, question, tables, max_turns):
    if args.agent == "pydantic":
        from ch07_mcp.agent import run_scoreboard_episode
        return run_scoreboard_episode(model, arm, question, tables)
    return run_episode_openai(
        client, model, arm, question, tables, max_turns)


def run_with_strategy(args, client, model, arm, question, tables,
                      max_turns) -> dict:
    """One (question, run) through the arm's strategy, if any."""
    strat = (ARMS.get(arm) or {}).get("strategy") or {}
    kind = strat.get("kind") if isinstance(strat, dict) else None
    if kind == "vote":
        vote_k = int(strat.get("k") or 5)
        eps = [_one_episode(args, client, model, arm, question, tables,
                            max_turns) for _ in range(vote_k)]
        winner, n = S.majority([e.get("answer") for e in eps])
        last = eps[-1]
        usage = {}
        for ep in eps:
            usage = _add_usage(usage, ep.get("usage"))
        return {
            "answer": winner,
            "trajectory": last.get("trajectory") or [],
            "usage": usage,
            "nudges": sum(e.get("nudges") or 0 for e in eps),
            "seconds": sum(e.get("seconds") or 0 for e in eps),
            "vote_k": vote_k,
            "vote_n": n,
            "vote_answers": [e.get("answer") for e in eps],
            "strategy": "vote",
            **{key: last[key] for key in ("stopped", "error") if key in last},
        }
    ep = _one_episode(args, client, model, arm, question, tables, max_turns)
    if kind != "selfcorrect":
        return ep
    call = S.last_data_call(ep.get("trajectory"))
    retried = False
    if call and S.empty_or_error(call.get("result")):
        try:
            replay = S.replay_call(call)
        except Exception as e:  # still give the agent the error
            replay = f"ERROR: replay failed: {e}"[:500]
        extra_q = S.retry_prompt(question, call, replay)
        ep2 = _one_episode(
            args, client, model, arm, extra_q, tables, max_turns)
        retried = True
        merged = {
            **ep2,
            "usage": _add_usage(ep.get("usage"), ep2.get("usage")),
            "seconds": (ep.get("seconds") or 0) + (ep2.get("seconds") or 0),
            "nudges": (ep.get("nudges") or 0) + (ep2.get("nudges") or 0),
            "trajectory": (ep.get("trajectory") or []) + (
                ep2.get("trajectory") or []),
        }
        ep = merged
    ep["strategy"] = "selfcorrect"
    ep["strategy_retried"] = retried
    return ep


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
    qs = load_questions(Path(args.questions), args.only, args.classes)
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
    qs = load_questions(Path(args.questions), args.only, args.classes)
    print(f"computing {len(qs)} truths", flush=True)
    truths = {q["id"]: compute_truth(q) for q in qs}
    print(f"truths ready, writing {C.RESULTS / f'episodes_{args.tag}.jsonl'}",
          flush=True)
    tables = table_listing()
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    out = C.RESULTS / f"episodes_{args.tag}.jsonl"
    done = load_done(out)
    client = make_client(args.base_url, args.api_key)
    for model in args.models:
        conf = collect_settings(model)
        conf["agent"] = args.agent   # which path served the tools
        if args.agent == "pydantic":
            conf["mcp_url"] = os.environ.get(
                "OPSPULSE_MCP_URL", "http://127.0.0.1:8765/mcp")
        for run_no in range(args.runs):
            for arm in args.arms:
                arm_runs = ARMS.get(arm, {}).get("runs")
                n_runs = args.runs if arm_runs is None else int(arm_runs)
                if run_no >= n_runs:
                    continue
                want = ARMS.get(arm, {}).get("classes")
                arm_qs = [q for q in qs if not want or q["class"] in want]
                for q in arm_qs:
                    if (model, arm, q["id"], run_no) in done:
                        continue
                    try:
                        ep = run_with_strategy(
                            args, client, model, arm, q["question"],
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
    ap.add_argument("--classes", nargs="+",
                    help="restrict to these question classes (A G …)")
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
