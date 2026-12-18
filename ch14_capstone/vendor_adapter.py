"""ch14_capstone/vendor_adapter.py: same 60 questions, their endpoint.

Does not grant L1. Their tools are not our guard. Dry-run only;
do not call a vendor while the local chain holds the machine.
Truths come from grade.compute_truth, which opens Trino.
"""
from openai import OpenAI

from scoreboard import config as C
from scoreboard.grade import compute_truth, grade_episode
from scoreboard.run import load_questions


def run_one(client: OpenAI, model: str, q: dict, truth) -> dict:
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": q["question"]}],
        max_completion_tokens=C.MAX_OUTPUT_TOKENS)
    text = resp.choices[0].message.content or ""
    answer = {"answer_type": "text", "text": text,
              "ambiguity_noted": False, "definition": ""}
    return grade_episode(q, truth, answer, "ch01", [])


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--api-key", default="sk-none")
    args = p.parse_args()
    client = OpenAI(base_url=args.base_url, api_key=args.api_key)
    qs = load_questions(C.QUESTIONS)
    for q in qs:
        g = run_one(client, args.model, q, compute_truth(q))
        print(q["id"], "PASS" if g["ok"] else "fail", g["reason"])
