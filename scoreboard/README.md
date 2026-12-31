# scoreboard/

The OpsPulse scoreboard: one fixed agent answers the same golden questions
against the platform, a deterministic grader checks each answer against a
truth computed from the data, and the gates turn the results into autonomy
levels L0 to L4. Chapter 3 builds it; every later chapter measures its
change with it.

## Run it

From the repository root, with the platform up, the data loaded and dbt
built (see `platform/`, `setup/` and `opspulse_dbt/`):

```bash
make scoreboard-test                      # offline unit tests, no model
make scoreboard-smoke                     # 2 questions, 1 run, quick check
make scoreboard ARMS=ch04 TAG=my-run      # full run, then the report
make gate TAG=my-run ARM=ch04             # fail if below a floor
```

`make scoreboard` resumes an interrupted run with the same `TAG`. The model
endpoint defaults to Ollama at `http://localhost:11434/v1`; override it
with `BASE_URL=...` or `SB_BASE_URL`. Every limit in `config.py` (turns,
tokens, timeouts) has an `SB_*` environment variable.

## Inputs

| File | What |
|---|---|
| `questions_v2.yaml` | The golden questions, by class (A metrics, B data quality, C lineage, D documents, E refusals, G clarify) |
| `levels.yaml` | The arms: which tools and context each chapter's level adds (`baseline` = `ch01`) |
| `gates.yaml` | Regression floors and the L1–L4 requirements |
| `tasks_f.yaml` | Class F coding tasks for the coding agent (Chapter 9) |
| `tasks_l3.yaml` | Incident tasks for self-healing (Chapter 11) |
| `retrieval_v2.yaml` | Retrieval questions (Chapter 6) |

## Code

| Module | What |
|---|---|
| `run.py` | Runs the fixed agent over the questions; writes episodes |
| `agent.py`, `tools.py`, `visibility.py`, `context.py` | The agent, its tools and what each level may see |
| `grade.py`, `truths_v2.py`, `lineage.py` | Truths from the data and the deterministic grader |
| `report.py`, `render.py` | Scoreboard JSON and table; fill numbers into Markdown |
| `gates.py` | Floors and autonomy levels |
| `strategy.py` | Chapter 8 strategies: self-correction and voting |
| `run_class_f.py`, `regrade_class_f.py` | Class F on Goose (Chapter 9) |
| `run_incidents.py`, `report_incidents.py` | Chapter 11 incident tasks |
| `explain.py` | Key-facts grader for explain questions |

## Results

Runs write to `results/`: `episodes_<tag>.jsonl` (one line per question
and run) and `scoreboard_<tag>.json` (the report). The full tagged runs
the book prints are kept there, so `make scoreboard-report TAG=<tag>` prints
the table of any 60-question run without a model; each chapter names the tag it reads. Smoke
runs and one-question checks are not kept.
