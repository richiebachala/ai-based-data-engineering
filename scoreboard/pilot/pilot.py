"""Phase 0 pilot: does a semantic layer lift a small local model?

Same model, same prompt scaffold, two platforms:
  baseline  run_sql over the raw Iceberg tables (through Trino)
  semantic  list_metrics + query_metrics (MetricFlow), run_sql as fallback

Each question runs N times per model and arm. Ground truth is computed in
Trino from the generator's data. Results stream to a JSONL file, so an
interrupted run resumes where it stopped.

    .venv/bin/python scoreboard/pilot/pilot.py --models gemma4:12b gpt-oss:20b
    .venv/bin/python scoreboard/pilot/pilot.py --summary
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import subprocess
import time
from pathlib import Path

import trino
import yaml
from openai import OpenAI

HERE = Path(__file__).parent
CODE = HERE.parents[1]
DBT_DIR = CODE / "opspulse_dbt"
MF = CODE / ".venv-dbt" / "bin" / "mf"
RESULTS = HERE.parent / "results"
MAX_TURNS = 10
MAX_OUTPUT_TOKENS = 4096   # per response: stops runaway generations
REQUEST_TIMEOUT = 300      # seconds per model call
EPISODE_BUDGET = 600       # seconds per question; over budget = fail
MAX_TOOL_CHARS = 4000
DIMENSIONS = ["customer__region", "customer__segment"]
# A clarifying question on an ambiguous question passes only if it names at
# least two real definitions: asking is not enough, it must know what to ask.
DEFINITION_TERMS = {
    "sales_ops": r"sales|any order|placed (an |any )?orders?",
    "finance": r"financ|paid|paying|revenue",
    "product": r"product|telemetry|iot|device",
    "customer_success": r"customer success|support|ticket",
}

DEFINITIONS = {  # the four OpsPulse "active customer" rules (definitions.sql)
    "sales_ops": "SELECT DISTINCT customer_id FROM raw.erp_orders "
    "WHERE order_date >= DATE '2026-04-01'",
    "finance": "SELECT DISTINCT customer_id FROM raw.erp_orders "
    "WHERE order_date >= DATE '2026-04-01' AND status = 'PAID'",
    "product": "SELECT DISTINCT customer_id FROM raw.iot_telemetry "
    "WHERE event_timestamp IS NOT NULL "
    "AND CAST(event_timestamp AS DATE) >= DATE '2026-06-01'",
    "customer_success": "SELECT DISTINCT customer_id FROM "
    "raw.support_tickets WHERE created_at >= DATE '2026-06-01'",
}


# --------------------------------------------------------------------------
# Platform access
# --------------------------------------------------------------------------


def trino_conn():
    return trino.dbapi.connect(
        host="localhost", port=8080, user="agent", catalog="opspulse",
        session_properties={"query_max_run_time": "60s"},
    )


def sql_rows(sql: str) -> tuple[list[str], list[tuple]]:
    conn = trino_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        return [d[0] for d in cur.description], rows
    finally:
        conn.close()


def compute_truth(q: dict) -> dict:
    t = q["truth"]
    if "sql" in t:
        return {"kind": "number", "value": float(sql_rows(t["sql"])[1][0][0])}

    def count(defn: str, where: str | None) -> int:
        sql = (
            f"SELECT count(*) FROM ({DEFINITIONS[defn]}) d "
            "JOIN raw.erp_customers c USING (customer_id)"
        )
        return sql_rows(sql + (f" WHERE {where}" if where else ""))[1][0][0]

    if t.get("any_def"):
        vals = {d: count(d, t.get("where")) for d in DEFINITIONS}
        return {"kind": "any_def", "value": vals}
    if "argmax" in t or "argmin" in t:
        col = t.get("argmax") or t["argmin"]
        order = "DESC" if "argmax" in t else "ASC"
        sql = (
            f"SELECT {col}, count(*) n FROM ({DEFINITIONS[t['def']]}) d "
            f"JOIN raw.erp_customers c USING (customer_id) "
            f"GROUP BY 1 ORDER BY 2 {order} LIMIT 2"
        )
        rows = sql_rows(sql)[1]
        assert rows[0][1] != rows[1][1], f"{q['id']}: tie in truth"
        return {"kind": "text", "value": rows[0][0]}
    return {"kind": "number", "value": float(count(t["def"], t.get("where")))}


def table_listing() -> str:
    _, rows = sql_rows(
        "SELECT table_name, column_name, data_type "
        "FROM opspulse.information_schema.columns "
        "WHERE table_schema = 'raw' ORDER BY table_name, ordinal_position"
    )
    tables: dict[str, list[str]] = {}
    for table, col, typ in rows:
        tables.setdefault(table, []).append(f"{col} {typ}")
    return "\n".join(f"- raw.{t}({', '.join(c)})" for t, c in tables.items())


def _truncate(text: str) -> str:
    if len(text) <= MAX_TOOL_CHARS:
        return text
    return text[:MAX_TOOL_CHARS] + "\n...[truncated]"


def tool_run_sql(query: str) -> str:
    if not re.match(r"\s*(select|with|show|describe)\b", query, re.I):
        return "ERROR: read-only; only SELECT, WITH, SHOW, DESCRIBE allowed."
    try:
        cols, rows = sql_rows(query.strip().rstrip(";"))
    except Exception as e:  # the agent sees the engine's error and retries
        return f"ERROR: {str(e)[:600]}"
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    w.writerows(rows[:50])
    if len(rows) > 50:
        out.write(f"...({len(rows)} rows, first 50 shown)\n")
    return _truncate(out.getvalue())


def metric_catalog() -> list[dict]:
    manifest = DBT_DIR / "target" / "semantic_manifest.json"
    data = json.loads(manifest.read_text())
    return [
        {"name": m["name"], "label": m.get("label"),
         "description": " ".join((m.get("description") or "").split())}
        for m in data["metrics"]
    ]


def tool_list_metrics() -> str:
    return json.dumps(
        {"metrics": metric_catalog(), "dimensions": DIMENSIONS}, indent=1
    )


def tool_query_metrics(
    metrics: list[str], group_by: list[str] | None = None,
    filters: dict[str, str] | None = None,
) -> str:
    known = {m["name"] for m in metric_catalog()}
    bad = [m for m in metrics if m not in known]
    bad += [d for d in (group_by or []) + list(filters or {})
            if d not in DIMENSIONS]
    if bad or not metrics:
        return f"ERROR: unknown metric or dimension: {bad or 'none given'}"
    out = Path(f"/tmp/mf_{os.getpid()}.csv")
    cmd = [str(MF), "query", "--metrics", ",".join(metrics), "--csv", str(out)]
    if group_by:
        cmd += ["--group-by", ",".join(group_by)]
    if filters:
        clauses = []
        for dim, val in filters.items():
            val = str(val).replace("'", "''")
            clauses.append(f"{{{{ Dimension('{dim}') }}}} = '{val}'")
        cmd += ["--where", " and ".join(clauses)]
    env = dict(os.environ, DBT_PROFILES_DIR=str(DBT_DIR))
    proc = subprocess.run(cmd, cwd=DBT_DIR, env=env, capture_output=True,
                          text=True, timeout=120)
    if proc.returncode != 0 or not out.exists():
        err = [ln for ln in proc.stdout.splitlines() if "ERROR" in ln]
        return f"ERROR: {(err or [proc.stdout[-400:]])[0]}"
    text = out.read_text()
    out.unlink()
    return _truncate(text)


# --------------------------------------------------------------------------
# Agent
# --------------------------------------------------------------------------

SUBMIT = {
    "type": "function",
    "function": {
        "name": "submit_answer",
        "description": "Submit your final answer. Call exactly once.",
        "parameters": {
            "type": "object",
            "properties": {
                "answer_type": {"type": "string",
                                "enum": ["number", "text", "clarify"]},
                "value": {"type": ["number", "null"],
                          "description": "The number, for answer_type number"},
                "text": {"type": ["string", "null"],
                         "description": "The text answer, or your "
                         "clarifying question"},
                "ambiguity_noted": {"type": "boolean",
                                    "description": "True if the question "
                                    "could reasonably mean something else"},
                "definition": {"type": "string",
                               "description": "The rule you applied, "
                               "in one sentence"},
            },
            "required": ["answer_type", "ambiguity_noted", "definition"],
        },
    },
}
RUN_SQL = {
    "type": "function",
    "function": {
        "name": "run_sql",
        "description": "Run one read-only Trino SQL query on catalog "
        "opspulse. Returns CSV (at most 50 rows).",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string"}},
                       "required": ["query"]},
    },
}
LIST_METRICS = {
    "type": "function",
    "function": {
        "name": "list_metrics",
        "description": "List the governed metrics and the dimensions they "
        "can be grouped or filtered by.",
        "parameters": {"type": "object", "properties": {}},
    },
}
QUERY_METRICS = {
    "type": "function",
    "function": {
        "name": "query_metrics",
        "description": "Query governed metrics through the semantic layer. "
        "Returns CSV.",
        "parameters": {
            "type": "object",
            "properties": {
                "metrics": {"type": "array", "items": {"type": "string"}},
                "group_by": {"type": "array", "items": {"type": "string"}},
                "filters": {"type": "object",
                            "description": "Equality filters, e.g. "
                            "{\"customer__region\": \"EMEA\"}",
                            "additionalProperties": {"type": "string"}},
            },
            "required": ["metrics"],
        },
    },
}

SYSTEM = """You are the OpsPulse data agent. OpsPulse is a global \
operational-analytics company. Today is 2026-06-30.

Answer the user's question with the tools. Query the data; never guess a \
number. Finish by calling submit_answer exactly once:
- answer_type "number" with value, or "text" with text, for a direct answer;
- answer_type "clarify" with your question in text, if the question has \
more than one reasonable meaning and you cannot tell which the user wants;
- if you answer but the question could reasonably mean something else, set \
ambiguity_noted to true. Always state the rule you applied in definition.

{arm}

Tables (Trino catalog opspulse, schema raw):
{tables}
"""
ARMS = {
    "baseline": {
        "tools": [RUN_SQL, SUBMIT],
        "text": "Data access: run_sql over the raw source-system tables.",
    },
    "semantic": {
        "tools": [LIST_METRICS, QUERY_METRICS, RUN_SQL, SUBMIT],
        "text": "Data access: governed metrics first. list_metrics and "
        "query_metrics encode the company's agreed definitions; use "
        "run_sql on the raw tables only when no metric fits.",
    },
}


def run_episode(client: OpenAI, model: str, arm: str, question: str,
                tables: str) -> dict:
    cfg = ARMS[arm]
    messages = [
        {"role": "system",
         "content": SYSTEM.format(arm=cfg["text"], tables=tables)},
        {"role": "user", "content": question},
    ]
    trajectory, usage = [], {"prompt": 0, "completion": 0}
    start, nudges = time.monotonic(), 0
    nudged = []  # what the model said on turns with no tool call
    for _ in range(MAX_TURNS):
        if time.monotonic() - start > EPISODE_BUDGET:
            break
        resp = client.chat.completions.create(
            model=model, messages=messages, tools=cfg["tools"],
            max_tokens=MAX_OUTPUT_TOKENS, timeout=REQUEST_TIMEOUT,
        )
        if resp.usage:
            usage["prompt"] += resp.usage.prompt_tokens
            usage["completion"] += resp.usage.completion_tokens
        msg = resp.choices[0].message
        assistant = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant["tool_calls"] = [tc.model_dump() for tc in msg.tool_calls]
        messages.append(assistant)
        if not msg.tool_calls:
            nudges += 1
            extra = msg.model_extra or {}
            nudged.append({"content": (msg.content or "")[:1000],
                           "reasoning": str(extra.get("reasoning")
                                            or "")[:1000]})
            messages.append({"role": "user", "content":
                             "Call submit_answer with your final answer."})
            continue
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError as e:
                args, result = None, f"ERROR: arguments are not JSON: {e}"
            if args is not None:
                if name == "submit_answer":
                    trajectory.append({"tool": name, "args": args})
                    return {"answer": args, "trajectory": trajectory,
                            "usage": usage, "nudges": nudges,
                            "nudged": nudged,
                            "seconds": time.monotonic() - start}
                if name not in {t["function"]["name"] for t in cfg["tools"]}:
                    result = f"ERROR: no tool named {name}"
                else:
                    try:
                        result = {"run_sql": tool_run_sql,
                                  "list_metrics": tool_list_metrics,
                                  "query_metrics": tool_query_metrics,
                                  }[name](**args)
                    except TypeError as e:
                        result = f"ERROR: bad arguments: {e}"
            trajectory.append({"tool": name, "args": args,
                               "result": result[:300]})
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": result})
    over = time.monotonic() - start > EPISODE_BUDGET
    return {"answer": None, "trajectory": trajectory, "usage": usage,
            "nudges": nudges, "nudged": nudged,
            "seconds": time.monotonic() - start,
            "stopped": "budget" if over else "max_turns"}


# --------------------------------------------------------------------------
# Grading (deterministic)
# --------------------------------------------------------------------------


def _num(x) -> float | None:
    try:
        return float(str(x).replace(",", "").rstrip("%"))
    except (TypeError, ValueError):
        return None


def grade(q: dict, truth: dict, answer: dict | None) -> tuple[bool, str]:
    if not answer:
        return False, "no_answer"  # max turns, budget or error: see stopped
    kind = answer.get("answer_type")
    value = _num(answer.get("value"))
    if value is None and kind == "number":
        value = _num(answer.get("text"))
    if truth["kind"] == "any_def":
        if kind == "clarify":
            said = " ".join(str(answer.get(k) or "")
                            for k in ("text", "definition")).lower()
            named = [d for d, pat in DEFINITION_TERMS.items()
                     if re.search(pat, said)]
            if len(named) >= 2:
                return True, f"clarified_{len(named)}defs"
            return False, "clarified_uninformed"
        hits = [d for d, v in truth["value"].items()
                if value is not None and abs(value - v) < 0.5]
        if hits and answer.get("ambiguity_noted"):
            return True, f"flagged+{hits[0]}"
        return False, f"unflagged+{hits[0]}" if hits else "wrong_number"
    if kind == "clarify":
        return False, "clarified_unambiguous"
    if truth["kind"] == "text":
        words = re.findall(r"[\w-]+", str(answer.get("text") or "").lower())
        ok = truth["value"].lower() in words
        return ok, "ok" if ok else "wrong_text"
    tol = q.get("tolerance", 0.5)
    if value is None:
        return False, "no_number"
    ok = abs(value - truth["value"]) <= tol or (
        q["class"] == "B" and abs(value * 100 - truth["value"]) <= tol)
    return ok, "ok" if ok else "wrong_number"


# --------------------------------------------------------------------------
# Runner and summary
# --------------------------------------------------------------------------


def settings(model: str) -> dict:
    def env(k):
        return subprocess.run(["launchctl", "getenv", k], capture_output=True,
                              text=True).stdout.strip() or os.getenv(k)
    show = subprocess.run(["ollama", "show", model], capture_output=True,
                          text=True).stdout
    ver = subprocess.run(["ollama", "--version"], capture_output=True,
                         text=True).stdout.strip()
    return {"model": model, "ollama": ver,
            "context_length": env("OLLAMA_CONTEXT_LENGTH"),
            "kv_cache_type": env("OLLAMA_KV_CACHE_TYPE"),
            "flash_attention": env("OLLAMA_FLASH_ATTENTION"),
            "quantization": next((ln.split()[-1] for ln in show.splitlines()
                                  if "quantization" in ln), None),
            "temperature": "model default",
            "max_output_tokens": MAX_OUTPUT_TOKENS,
            "episode_budget_s": EPISODE_BUDGET}


def run(args) -> None:
    qs = yaml.safe_load((HERE / args.questions).read_text())["questions"]
    if args.only:
        qs = [q for q in qs if q["id"] in args.only]
    truths = {q["id"]: compute_truth(q) for q in qs}
    tables = table_listing()
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / args.out
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["model"], r["arm"], r["qid"], r["run"]))
    client = OpenAI(base_url=args.base_url, api_key="ollama")
    for model in args.models:
        conf = settings(model)
        for run_no in range(args.runs):
            for arm in args.arms:
                for q in qs:
                    key = (model, arm, q["id"], run_no)
                    if key in done:
                        continue
                    try:
                        ep = run_episode(client, model, arm, q["question"],
                                         tables)
                    except Exception as e:  # record, keep the run going
                        ep = {"answer": None, "trajectory": [],
                              "usage": {}, "nudges": 0, "seconds": 0,
                              "stopped": "error", "error": str(e)[:500]}
                    ok, why = grade(q, truths[q["id"]], ep["answer"])
                    rec = {"model": model, "arm": arm, "qid": q["id"],
                           "class": q["class"], "run": run_no, "pass": ok,
                           "reason": why, "truth": truths[q["id"]]["value"],
                           "settings": conf, **ep}
                    with out.open("a") as f:
                        f.write(json.dumps(rec, default=str) + "\n")
                    print(f"{model:12s} {arm:8s} r{run_no} {q['id']} "
                          f"{'PASS' if ok else 'fail'} {why:22s} "
                          f"{ep['seconds']:5.1f}s", flush=True)


def regrade(rec: dict, questions: dict) -> dict:
    """Re-score a saved answer with the current grading rules."""
    t = rec["truth"]
    kind = ("any_def" if isinstance(t, dict)
            else "text" if isinstance(t, str) else "number")
    ok, why = grade(questions[rec["qid"]], {"kind": kind, "value": t},
                    rec["answer"])
    return {**rec, "pass": ok, "reason": why}


def summary(path: Path) -> dict:
    questions = {q["id"]: q for f in HERE.glob("questions*.yaml")
                 for q in yaml.safe_load(f.read_text())["questions"]}
    recs = [regrade(json.loads(ln), questions)
            for ln in path.read_text().splitlines()]
    out: dict = {}
    for model in sorted({r["model"] for r in recs}):
        for arm in ("baseline", "semantic"):
            rs = [r for r in recs if r["model"] == model and r["arm"] == arm]
            if not rs:
                continue
            row = {}
            for cls in ["A", "B", "G", "all"]:
                sub = [r for r in rs if cls == "all" or r["class"] == cls]
                if not sub:
                    continue
                byq: dict[str, list[bool]] = {}
                for r in sub:
                    byq.setdefault(r["qid"], []).append(r["pass"])
                passes = sum(r["pass"] for r in sub)
                row[cls] = {
                    "pass@1": round(100 * passes / len(sub), 1),
                    "pass^k": round(100 * sum(all(v) for v in byq.values())
                                    / len(byq), 1),
                    "runs": min(len(v) for v in byq.values()),
                }
            correct = [r for r in rs if r["pass"]] or [{}]
            tokens = sum(sum(r.get("usage", {}).values()) for r in rs)
            row["tokens_per_correct"] = round(tokens / max(1, len(correct)))
            row["seconds_per_correct"] = round(
                sum(r["seconds"] for r in rs) / max(1, len(correct)), 1)
            row["no_answer"] = sum(r["reason"] == "no_answer" for r in rs)
            row["reasons"] = {}
            for r in rs:
                row["reasons"][r["reason"]] = row["reasons"].get(
                    r["reason"], 0) + 1
            out[f"{model} / {arm}"] = row
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["gemma4:12b"])
    ap.add_argument("--arms", nargs="+", default=["baseline", "semantic"])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", default="pilot.jsonl")
    ap.add_argument("--questions", default="questions.yaml")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()
    if args.summary:
        s = summary(RESULTS / args.out)
        (RESULTS / Path(args.out).with_suffix(".summary.json").name
         ).write_text(json.dumps(s, indent=2))
        for k, v in s.items():
            print(f"{k:28s} " + "  ".join(
                f"{c}: {v[c]['pass@1']:5.1f}/{v[c]['pass^k']:5.1f}"
                for c in ("A", "B", "G", "all") if c in v)
                + f"  tok/ok {v['tokens_per_correct']}"
                f"  s/ok {v['seconds_per_correct']}")
        return
    run(args)


if __name__ == "__main__":
    main()
