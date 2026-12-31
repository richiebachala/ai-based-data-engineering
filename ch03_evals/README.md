# Chapter 3: Evals First
# Book: AI-Based Data Engineering (Packt)

Runs on the default compose services with the OpsPulse data generated and
the dbt project built. The scoreboard itself lives in `scoreboard/`; this
folder holds the judge listings. The judge is gpt-oss-20b, an open-weight
model from a different family than the Gemma 4 agent, driven by DeepEval
(installed by `requirements-v2.txt` in `.venv`):

```bash
ollama pull gpt-oss:20b
```

The judge needs about 14 GB, so run it after the agent run finishes and let
Ollama unload one model to load the other. Set `DEEPEVAL_TELEMETRY_OPT_OUT=1`
so the eval run sends nothing off your machine.

## Files

| File | Description |
|------|-------------|
| `judge_explain.py` | Section 3.6, Listing 3-8: grades the class X explanations. The key-facts check runs first (code), then two G-Eval calls on gpt-oss:20b: the question's rubric (a 0-1 score) and a strict yes/no "does the answer state every key fact?". Writes `scoreboard/results/judge_<tag>.jsonl`; finished episodes are skipped, so a stopped run resumes |
| `calibrate_judge.py` | Listing 3-9: Cohen's kappa between the judge's yes/no and the key-facts check; `--labels` swaps in your own labels. Writes `scoreboard/results/scoreboard_judge-<tag>.json` |

Listings 3-1 to 3-7, 3-10 and 3-11 (questions, graders, gates) are code in
`scoreboard/`, not here.

## What the chapter builds

- **A ruler:** 60 golden questions whose answers are computed from the
  generated data, graded on a fixed agent and a fixed model.
- **Truth checked twice:** every truth is computed by two separate paths,
  the grader registry and `truths_v2.py`, and Listing 3-2 fails on any
  difference.
- **Deterministic grading first:** the four-counts grader accepts any of the
  four team numbers, but only if the agent says it had to choose.
- **pass@1, pass^3 and refusals:** reported per class, with tokens and
  seconds per correct answer beside accuracy.
- **Path grading:** each run records its tool-call trajectory, and a question
  can require or forbid tools (d04 requires `read_document`).
- **One calibrated judge:** gpt-oss-20b grades what code cannot; its
  agreement with the key-facts check is measured (kappa = 0.71 in the
  chapter's run).
- **Gates:** `make gates` writes floors from the baseline run; `make gate`
  exits with an error when a class falls below its floor (the broken arm
  fails with A at 0/33 against a floor of 22). The agent stays at L0.
- **Scoreboard level:** `ch03` in `scoreboard/levels.yaml` is `ch02`
  unchanged; evals measure the platform, they do not change it.
