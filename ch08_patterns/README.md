# Chapter 8: Workflows vs Agents, Earned Autonomy
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far, including the `opspulse-data` MCP server.
Nothing new runs in a container and no new package joins
`requirements-v2.txt`; every listing uses PydanticAI. Two listings use a
second model: the evaluator-optimizer and the sub-agent comparison run
gpt-oss-20b, the scoreboard's judge, as a critic or an orchestrator. The
parallel measurement changes `OLLAMA_NUM_PARALLEL` for the length of one
measurement. On a 24 GB laptop the two models may not fit together, and each
swap costs seconds.

## Files

| File | Description |
|------|-------------|
| `models.py` | Listing 8-1: the agent model, the judge and usage |
| `chain.py` | Listing 8-2: a column description in three steps (a prompt chain with a check) |
| `router.py` | Listing 8-3: alert triage with a typed route |
| `alerts.yaml` | Ten labelled OpsPulse alerts, two per kind, two unknown; the router must not see `label` |
| `parallel.py` | Listing 8-4: the chain over every column of a table at once, with a semaphore. Listing 8-5 measures it at `OLLAMA_NUM_PARALLEL` 1, 2 and 4 |
| `evaluator_optimizer.py` | Listing 8-6: YAML for `stg_crm_accounts`, written, checked by dbt, scored by the judge and improved |
| `fixtures/` | `stg_crm_accounts.sql`, the scratch model copied into `opspulse_dbt` only for the evaluator-optimizer run |
| `plan_execute_verify.py` | Listing 8-7: a typed plan with checked steps |
| `ralph/` | Listing 8-8: `ralph.sh` runs one fresh session per iteration; `step.py` describes the first open column in `columns.txt` using `PROMPT.md` and the chain from Listing 8-2 |
| `orchestrator.py` | Listing 8-9: rename impact with sub-agents |
| `budget.py` | Listing 8-11: a hard budget and a partial answer |
| `tests/` | `test_router.py` (offline shape of the alert set; routing needs the model), `test_gates_l2.py` (L2 is written and locked, no class F yet) |

Listing 8-10 is two levels in `scoreboard/levels.yaml`, 8-12 is the L2 block
in `scoreboard/gates.yaml`, and 8-13 is the `make gate` command that checks it.

## What the chapter builds

- **Alert triage as a router:** scored 27 of 30 on the labelled set and sent
  the Trino CPU alert to a person; it still sent "active customers moved" to
  volume drop.
- **Column descriptions as a checked chain:** seven columns of
  `stg_iot_telemetry` took 773.0 s at one Ollama slot, 657.8 s at two and
  1,153.6 s at four.
- **Evaluator-optimizer:** the CRM staging YAML loop ran four iterations and
  `improve()` returned `passed=False` (17,873 tokens, 568 s).
- **Plan, execute, verify:** three plans for the IoT null share all
  verified at 0.0400 (2,794 / 69,847).
- **Orchestrator:** the column-rename orchestrator returned an `Impact` on
  3 of 12 runs; none matched lineage.
- **Budgets:** a hard limit the model cannot change, returning a partial
  answer.
- **L2 written and locked in the gates.** Scoreboard levels
  `ch08_selfcorrect` and `ch08_vote5` in `scoreboard/levels.yaml` compare
  self-correction with majority-of-five on tokens per correct answer.
