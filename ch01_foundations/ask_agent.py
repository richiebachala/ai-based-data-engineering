"""Ask a local model one business question. One tool: run_sql."""
import argparse
import json
import os
import re

import trino
from openai import OpenAI

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
MODEL = os.getenv("OLLAMA_MODEL", "gemma4:12b")
TRINO = dict(host="localhost", port=8080, user="agent",
             catalog="opspulse")

RUN_SQL = {"type": "function", "function": {
    "name": "run_sql",
    "description": "Run one read-only Trino SQL query. Returns CSV, "
                   "at most 50 rows.",
    "parameters": {"type": "object", "required": ["query"],
                   "properties": {"query": {"type": "string"}}}}}


def rows(sql):
    cur = trino.dbapi.connect(**TRINO).cursor()
    cur.execute(sql)
    return [d[0] for d in cur.description], cur.fetchall()


def run_sql(query):
    if not re.match(r"\s*(select|with|show|describe)\b", query, re.I):
        return "ERROR: read-only; only SELECT, WITH, SHOW, DESCRIBE."
    try:
        cols, data = rows(query.strip().rstrip(";"))
    except Exception as e:  # the model sees the error and retries
        return f"ERROR: {str(e)[:600]}"
    lines = [",".join(cols)] + [",".join(map(str, r)) for r in data[:50]]
    return "\n".join(lines)[:4000]


def system_prompt():
    _, cols = rows("SELECT table_name, column_name, data_type FROM "
                   "opspulse.information_schema.columns WHERE "
                   "table_schema = 'raw' ORDER BY 1, ordinal_position")
    tables = {}
    for t, c, d in cols:
        tables.setdefault(t, []).append(f"{c} {d}")
    listing = "\n".join(f"- raw.{t}({', '.join(c)})"
                        for t, c in tables.items())
    return ("You are the OpsPulse data agent. Today is 2026-06-30. "
            "Answer the question with run_sql; never guess a number.\n\n"
            f"Tables (Trino catalog opspulse, schema raw):\n{listing}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="?",
                    default="How many active customers do we have?")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    messages = [{"role": "system", "content": system_prompt()},
                {"role": "user", "content": args.question}]
    if args.dry_run:
        print(json.dumps([messages, [RUN_SQL]], indent=2))
        return
    client = OpenAI(base_url=BASE_URL, api_key="ollama")
    for _ in range(10):
        msg = client.chat.completions.create(
            model=MODEL, messages=messages, tools=[RUN_SQL]
        ).choices[0].message
        messages.append(msg.model_dump(exclude_none=True))
        if not msg.tool_calls:
            print("\nANSWER:", msg.content)
            return
        for call in msg.tool_calls:
            query = json.loads(call.function.arguments)["query"]
            print("SQL>", query)
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": run_sql(query)})
    print("No answer after 10 turns.")


if __name__ == "__main__":
    main()
