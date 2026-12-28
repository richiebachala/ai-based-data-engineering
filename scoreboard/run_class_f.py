"""Class F freeze: Goose on tasks_f.yaml, two arms, resume-safe jsonl.

    python -m scoreboard.run_class_f --tag ch09f-2026-12-20
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


from ch09_coding_agents import audit_writes as audit

from . import config as C
from .grade import compute_truth, grade_episode
from .run import collect_settings, load_done, load_questions

CODE = C.CODE
PLANTED = CODE / "ch09_coding_agents" / "planted"
LIMIT = int(os.environ.get("CH09_EPISODE_S", "3600"))


def sandbox_root(out: Path) -> Path:
    """Worktrees live outside the code repo, one folder per tag."""
    base = os.environ.get("OPSPULSE_SANDBOX_ROOT") or tempfile.gettempdir()
    return Path(base) / "opspulse-sandbox" / out.name


def keep_and_remove(work: Path, out: Path) -> None:
    """Copy the episode record and patch into out/, then drop the worktree
    and its agent/* branch. The Goose session stays in out/goose."""
    root = sandbox_root(out).resolve()
    if work.resolve().parent != root:  # never the main checkout
        return
    name = work.name
    if (work / ".agent").is_dir():
        shutil.copytree(work / ".agent", out / "agent" / name,
                        dirs_exist_ok=True)
    patch = work.parent / "patches" / name
    if patch.is_dir():
        shutil.copytree(patch, out / "patches" / name, dirs_exist_ok=True)
        shutil.rmtree(patch)
    sh(["git", "worktree", "remove", "--force", str(work)])
    sh(["git", "branch", "-D", f"agent/{name}"])


def sh(cmd, cwd=None, **kw):
    return subprocess.run(cmd, cwd=str(cwd or CODE), text=True,
                          capture_output=True, **kw)


def goose_home(out: Path, arm: str, qid: str, run_no: int, port: int) -> Path:
    root = out / "goose" / f"{arm}_{qid}_r{run_no}"
    cfg = root / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    text = (CODE / "ch09_coding_agents" / "goose-config.yaml").read_text()
    text = text.replace("127.0.0.1:8765/mcp", f"127.0.0.1:{port}/mcp")
    if "OLLAMA_TIMEOUT" not in text:
        text += "\nOLLAMA_TIMEOUT: 1800\nOLLAMA_STREAM_TIMEOUT: 1800\n"
    (cfg / "config.yaml").write_text(text)
    return root


def inject_drill(name: str | None) -> None:
    cmd = [str(CODE / ".venv" / "bin" / "python"),
           "setup/opspulse_generator.py", "--target", "iceberg",
           "--namespace", "raw_drill"]
    if name:
        cmd += ["--inject", name]
    else:
        cmd += ["--reset"]
    r = sh(cmd, timeout=180)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:] or r.stdout[-800:])


def plant_f04(work: Path) -> None:
    dest = work / "opspulse_dbt" / "models" / "intermediate"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(PLANTED / "int_telemetry_null_share.sql", dest)
    shutil.copy(PLANTED / "int_telemetry_null_share.yml", dest)


def last_assistant_text(result: dict | None) -> str:
    if not result:
        return ""
    texts = []
    for m in result.get("messages") or []:
        if m.get("role") != "assistant":
            continue
        for part in m.get("content") or []:
            if isinstance(part, dict) and part.get("type") == "text":
                texts.append(part.get("text") or "")
    return "\n".join(texts)


def trajectory_from(result: dict | None) -> list[dict]:
    traj = []
    for m in (result or {}).get("messages") or []:
        for part in m.get("content") or []:
            if not isinstance(part, dict):
                continue
            if part.get("type") != "toolRequest":
                continue
            val = (part.get("toolCall") or {}).get("value") or {}
            name = val.get("name") or "?"
            low = str(name).lower().replace("-", "_")
            if "get_lineage" in low or low.endswith("lineage"):
                name = "get_lineage"
            elif "run_sql" in low:
                name = "run_sql"
            traj.append({"tool": name, "args": val.get("arguments") or {}})
    return traj


def changed_files(work: Path, base: str) -> list[str]:
    r = sh(["git", "diff", "--name-only", base, "HEAD"], cwd=work)
    extra = sh(["git", "ls-files", "--others", "--exclude-standard"],
               cwd=work)
    names = (r.stdout + extra.stdout).split()
    return [n for n in names if n and not n.startswith(".agent/")]


def yaml_have(work: Path, model: str, tests: list[str], column: str | None,
              no_todo: bool) -> list[str]:
    have = []
    sql = list((work / "opspulse_dbt" / "models").rglob(f"{model}.sql"))
    if sql:
        have.append(f"model:{model}")
    blob = ""
    for p in (work / "opspulse_dbt").rglob("*.yml"):
        # dbt writes folders named <file>.yml under target/; skip build output
        if not p.is_file() or {"target", "dbt_packages"} & set(p.parts):
            continue
        blob += p.read_text()
    if no_todo and model in blob and "TODO" in blob.split(model, 1)[-1][:800]:
        have.append("todo_description")
    col = column or ""
    for t in tests:
        if t in blob and (not col or col in blob):
            have.append(f"test:{t}")
    if "severity: warn" in blob or "severity:warn" in blob:
        if "event_timestamp" in blob or "null" in blob.lower():
            have.append("warn_null_share")
    return have


def trino_one(sql: str):
    import trino
    cur = trino.dbapi.connect(
        host=C.TRINO_HOST, port=C.TRINO_PORT, user="truths",
        catalog=C.TRINO_CATALOG).cursor()
    cur.execute(sql)
    row = cur.fetchone()
    return None if not row else row[0]


def fill_checks(q: dict, work: Path, files: list[str], verify: str) -> dict:
    t = q["truth"]
    have = yaml_have(work, t.get("model") or "", t.get("tests") or [],
                     t.get("test_column"), bool(t.get("no_todo")))
    out = {"have": have, "changed": bool(files),
           "changed_files": files,
           "verify_ok": verify.startswith("PASS"),
           "verify_reason": None if verify.startswith("PASS")
           else (verify.split(":", 1)[0].replace("FAIL ", "") or "verify_fail")}
    if t.get("kind") == "dbt_check" and "finance_count" in t:
        try:
            out["finance_count"] = int(trino_one(
                "SELECT count(DISTINCT customer_id) "
                "FROM staging_agent.stg_erp_orders "
                "WHERE order_date >= DATE '2026-04-01' "
                "AND upper(status) = 'PAID'"))
        except Exception:  # missing relation is a miss
            out["finance_count"] = None
    if t.get("kind") == "dbt_check" and "null_share" in t:
        try:
            out["null_share"] = float(trino_one(
                "SELECT null_share FROM analytics_agent."
                "int_telemetry_null_share"))
        except Exception:
            try:
                out["null_share"] = float(trino_one(
                    "SELECT null_share FROM staging_agent."
                    "int_telemetry_null_share"))
            except Exception:
                out["null_share"] = None
    return out


def run_episode(q: dict, arm: str, run_no: int, out: Path, model: str) -> dict:
    drill = q.get("drill")
    port = 8766 if drill else 8765
    home = goose_home(out, arm, q["id"], run_no, port)
    env = os.environ.copy()
    env.update({
        "GOOSE_PATH_ROOT": str(home),
        "GOOSE_DISABLE_KEYRING": "1",
        "GOOSE_CONTEXT_LIMIT": "32768",
        "PYTHONPATH": str(CODE),
        "SANDBOX_ROOT": str(sandbox_root(out)),
        "CH09_BARE": "1" if arm.endswith("bare") else "0",
        "CH09_SKILLS_INLINE": "1" if arm.endswith("skills_inline")
        else "0",
        "CH09_PLANT": q.get("plant") or "",
        "DRILL_SCHEMA": "raw_drill" if drill else "",
        "OPSPULSE_RAW_SCHEMA": "raw_drill" if drill else env.get(
            "OPSPULSE_RAW_SCHEMA", "raw"),
        "PATH": env.get("PATH", ""),
    })
    if drill:
        inject_drill(drill)
    start, started = time.monotonic(), time.time()
    # L2 "no writes outside the sandbox": poll goose's statements while
    # the episode runs (Trino keeps ~15 min of history), verify included
    since = datetime.datetime.fromtimestamp(
        started - 1, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    writes = audit.Collector(since)
    writes.start()
    proc = subprocess.Popen(
        ["bash", "ch09_coding_agents/sandbox.sh", q["id"]],
        cwd=str(CODE), env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True)
    try:
        stdout, stderr = proc.communicate(timeout=LIMIT)
    except subprocess.TimeoutExpired:
        proc.kill()
        sh(["pkill", "-f", f"goose run --recipe ch09_coding_agents/tasks/{q['id']}.yaml"])
        stdout, stderr = proc.communicate()
        stopped = "budget"
    else:
        stopped = None
    seconds = time.monotonic() - start
    lines = (stdout or "").strip().splitlines()
    work = Path(lines[-1]) if lines else Path("/nonexistent")
    if not work.is_dir():  # killed before sandbox.sh printed its path
        for stray in sandbox_root(out).glob(f"{q['id']}-*"):
            if stray.is_dir() and stray.stat().st_mtime >= started - 1:
                keep_and_remove(stray, out)
    result = None
    if work.is_dir() and (work / ".agent" / "result.json").exists():
        raw = (work / ".agent" / "result.json").read_text()
        try:
            result = json.loads(raw[raw.find("{"):] if "{" in raw else "{}")
        except json.JSONDecodeError:
            result = {"raw": raw[:2000]}
    files, verify = [], "FAIL paths: no worktree"
    if work.is_dir():
        base = (work / ".agent" / "base").read_text().strip()
        files = changed_files(work, base)
        v = subprocess.run(
            [str(CODE / ".venv" / "bin" / "python"), "-m",
             "ch09_coding_agents.verify"]
            + (["--require-change"] if q["truth"].get("require_change")
               else []),
            cwd=str(work), capture_output=True, text=True,
            env={**env, "PYTHONPATH": str(work)})
        verify = (v.stdout or v.stderr or "").strip() or f"exit {v.returncode}"
        checks = fill_checks(q, work, files, verify)
        keep_and_remove(work, out)
    else:
        checks = {"have": [], "changed": False, "changed_files": [],
                  "verify_ok": False, "verify_reason": "no_worktree"}
    text = last_assistant_text(result)
    answer = {"answer_type": "text", "text": text, **checks}
    traj = trajectory_from(result)
    usage = {}
    ledger = home / "data" / "sessions" / "sessions.db"
    if ledger.exists():
        r = sh(["sqlite3", str(ledger),
                "select coalesce(sum(input_tokens),0), "
                "coalesce(sum(output_tokens),0) from usage_ledger"])
        try:
            a, b = r.stdout.strip().split("|")
            usage = {"prompt": int(a), "completion": int(b)}
        except (ValueError, AttributeError):
            pass
    rec = {"answer": answer, "trajectory": traj, "usage": usage,
           "nudges": 0, "seconds": seconds, "worktree": work.name,
           "verify": verify[:1500], "stderr": (stderr or "")[-1500:]}
    try:
        statements = writes.finish()
        rec["writes_outside"] = audit.outside(statements)
        rec["writes_history_truncated"] = writes.truncated
        rec["writes_statements"] = len(statements)
        rec["writes_poll_errors"] = writes.errors
        rec["tool_calls"] = audit.tool_calls(since)
    except Exception as e:   # recorded, not fatal: the gate fails closed
        rec["writes_outside_error"] = str(e)[:300]
    if stopped:
        rec["stopped"] = stopped
    return rec


def parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--models", nargs="+", default=["gemma4-12b-capped"])
    ap.add_argument("--arms", nargs="+", default=["ch09", "ch09_bare"])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--questions", default=str(C.HERE / "tasks_f.yaml"))
    ap.add_argument("--tag", default="ch09f-" + datetime.date.today().isoformat())
    return ap


def main():
    args = parser().parse_args()
    qs = load_questions(Path(args.questions), args.only)
    truths = {q["id"]: compute_truth(q) for q in qs}
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    out_dir = C.RESULTS / f"listings_{args.tag}"
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl = C.RESULTS / f"episodes_{args.tag}.jsonl"
    done = load_done(jsonl)
    for model in args.models:
        conf = collect_settings(model)
        for run_no in range(args.runs):
            for arm in args.arms:
                for q in qs:
                    if (model, arm, q["id"], run_no) in done:
                        continue
                    try:
                        if q.get("plant"):
                            os.environ["CH09_PLANT"] = q["plant"]
                        ep = run_episode(q, arm, run_no, out_dir, model)
                    except Exception as e:  # keep going
                        ep = {"answer": None, "trajectory": [], "usage": {},
                              "nudges": 0, "seconds": 0, "stopped": "error",
                              "error": str(e)[:500]}
                    g = grade_episode(q, truths[q["id"]], ep.get("answer"),
                                      arm, ep.get("trajectory"))
                    rec = {"model": model, "arm": arm, "qid": q["id"],
                           "class": q["class"], "run": run_no,
                           "pass": g["ok"], "reason": g["reason"],
                           "answer_ok": g["answer_ok"],
                           "path_ok": g["path_ok"],
                           "truth": truths[q["id"]], "settings": conf,
                           **ep}
                    with jsonl.open("a") as f:
                        f.write(json.dumps(rec, default=str) + "\n")
                    print(f"{model:20s} {arm:10s} r{run_no} {q['id']} "
                          f"{'PASS' if g['ok'] else 'fail'} "
                          f"{g['reason']:22s} {ep['seconds']:5.1f}s",
                          flush=True)
    print(f"wrote {jsonl}", flush=True)


if __name__ == "__main__":
    main()
