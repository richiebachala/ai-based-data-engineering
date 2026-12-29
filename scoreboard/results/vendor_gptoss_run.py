"""Driver for Ch14 TODO(run): gpt-oss-20b (Ollama /v1, no tools) through
ch14_capstone.vendor_adapter's SHAPE + parse + grade_episode. Saves raw
replies. Usage: vendor_gptoss_run.py TAG RUNS [id ...]"""
import json, sys, time
from openai import OpenAI
from ch14_capstone.vendor_adapter import SHAPE, parse
from scoreboard import config as C
from scoreboard.grade import compute_truth, grade_episode
from scoreboard.run import load_questions

tag, runs, ids = sys.argv[1], int(sys.argv[2]), set(sys.argv[3:])
qs = [q for q in load_questions(C.QUESTIONS) if not ids or q["id"] in ids]
truths = {q["id"]: compute_truth(q) for q in qs}
client = OpenAI(base_url="http://localhost:11434/v1", api_key="sk-none")
out = open(f"scoreboard/results/vendor_{tag}.jsonl", "a")
for r in range(runs):
    for q in qs:
        t0 = time.monotonic()
        try:
            resp = client.chat.completions.create(
                model="gpt-oss:20b",
                messages=[{"role": "user", "content": q["question"]}],
                response_format=SHAPE,
                max_completion_tokens=C.MAX_OUTPUT_TOKENS)
            raw = resp.choices[0].message.content or ""
            usage = {"prompt": resp.usage.prompt_tokens,
                     "completion": resp.usage.completion_tokens}
            g = grade_episode(q, truths[q["id"]], parse(raw), "ch01", [])
        except Exception as e:
            raw, usage = "", {}
            g = {"ok": False, "reason": "error:" + str(e)[:200]}
        rec = {"id": q["id"], "class": q["class"], "run": r,
               "ok": g["ok"], "reason": g["reason"], "raw": raw,
               "usage": usage, "seconds": round(time.monotonic() - t0, 1)}
        out.write(json.dumps(rec) + "\n"); out.flush()
        print(r, q["id"], g["ok"], g["reason"], rec["seconds"], flush=True)
