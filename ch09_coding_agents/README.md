# Chapter 9: Coding agents

A coding agent (Goose with Gemma 4 12B) makes one dbt change in a throwaway
git worktree. It checks its own work with `verify.py`; a person reads the
patch and decides whether to apply it.

| File | What it is | Book |
|---|---|---|
| `goose-config.yaml` | Goose config: Ollama model, the developer tools, the Chapter 7 data server | Listing 9-1 |
| `Modelfile` | `gemma4:12b` with a 4,096-token reply limit (`gemma4-12b-capped`) | Section 9.2 |
| `../AGENTS.md` | The project rules Goose reads at session start | Listing 9-4 |
| `../.agents/skills/opspulse-dbt-conventions/` | The dbt conventions skill and its scaffold script | Listing 9-5 |
| `../.agents/skills/opspulse-metric-definitions/`, `../.agents/skills/opspulse-incident-runbook/` | The other two Skills, `SKILL.md` only | Section 9.4 |
| `anti_patterns.py` | SQL anti-pattern checks (`= NULL`, integer division, `select *`, `UNION`) | Listing 9-6 |
| `test_gen.py` | Proposed `data_tests:` from a column profile; `python -m ch09_coding_agents.test_gen raw.erp_orders` | Listing 9-9 |
| `verify.py` | The agent's six checks, cheapest first | Listing 9-7 |
| `sqlcheck.py` | The Chapter 7 SQL guard, applied to compiled dbt SQL | Section 9.5 |
| `sandbox.sh` | One episode: worktree, Goose run, commit, patch | Listing 9-11 |
| `drill_server.py` | The Chapter 7 data server, reading a drill namespace | Section 9.7 |
| `unit_tests/int_telemetry_null_share_unit.yml`, `unit_test_demo.sh` | The null-share unit test; the script builds it on the f04 plant (fails) and on the cast fix (passes) in a scratch worktree | Listing 9-10 |
| `audit_writes.py` | Counts user `goose`'s writes to schemas not ending in `_agent`; `Collector` polls Trino's history every 60 s while the episode runs, and the class F runner records the count per episode | Section 9.6 |
| `tasks/` | Goose recipes for the class F tasks `f01`–`f06` | Listing 9-2, Table 9-2 |
| `planted/` | The f04 plant: an integer-division bug in the null-share model | Section 9.5 |

Listing 9-3 is the `goose run` command, 9-8 is the `retry` block a recipe can
carry, 9-12 is the f05 entry in `scoreboard/tasks_f.yaml`, and 9-14 is the
`make gate` command for L2.

## Before you start

You need the stack from Chapter 2 running and these four things:

1. Ollama with `gemma4:12b` and a 32,768-token context. Set
   `OLLAMA_CONTEXT_LENGTH=32768` before Ollama starts. The book's runs
   use that context. Then build the capped tag Goose uses:
   `ollama create gemma4-12b-capped -f ch09_coding_agents/Modelfile`.
   Goose's own `GOOSE_MAX_TOKENS` does not limit Ollama's replies.
2. Goose 1.63.0, the version every listing ran against. The official
   script installs it on macOS and Linux into `~/.local/bin`:

   ```bash
   curl -fsSL https://github.com/aaif-goose/goose/releases/download/stable/download_cli.sh \
     | GOOSE_VERSION=v1.63.0 CONFIGURE=false bash
   goose --version   # 1.63.0
   ```

   `brew install block-goose-cli` installs the newest release instead.
   Copy `goose-config.yaml` to `~/.config/goose/config.yaml`, or set
   `GOOSE_PATH_ROOT` to keep a separate Goose home for the book.
3. The dbt environment from Chapter 2, with `dbt` on your `PATH`. The
   `agent` target in `opspulse_dbt/profiles.yml` connects as Trino user
   `goose`.
4. The Chapter 7 data server, running as the same user:

```bash
OPSPULSE_AGENT=goose python -m ch07_mcp.server
```

The server listens on `127.0.0.1:8765`, the address in `goose-config.yaml`.
Leave it running while the agent works.

## Run one task

From the repository root. Commit your own changes first: the worktree
starts from `HEAD`.

```bash
ch09_coding_agents/sandbox.sh f01
```

The script prints the worktree it made. Goose works only inside that
worktree, on its own branch, and builds into the `_agent` schemas, so a
bad change never touches the shared models.

To check a change yourself, run the agent's checks from the worktree root:

```bash
python -m ch09_coding_agents.verify
```

It prints `PASS` and the changed models, or the first stage that failed.

## Drilled tasks (f03, f05)

These tasks run on data with an incident planted in it. Write the drill
into the scratch namespace `raw_drill`, start the data server on the drill
instead of the plain one, and tell `sandbox.sh` which namespace to use:

```bash
python setup/opspulse_generator.py --target iceberg \
    --namespace raw_drill --inject late_partition
OPSPULSE_AGENT=goose OPSPULSE_RAW_SCHEMA=raw_drill \
    python -m ch09_coding_agents.drill_server
DRILL_SCHEMA=raw_drill ch09_coding_agents/sandbox.sh f05
```

Run one drill per task: regenerate `raw_drill` with only that task's drill
before each episode. The agent still asks for tables in schema `raw`; dbt
and the data server both read `raw_drill`, so every route the agent has
shows the same data. The setting lives in the episode's environment, not
in a file the agent can edit. Reset the namespace afterwards with
`--namespace raw_drill --reset`.

## What a run leaves behind

| Where | What |
|---|---|
| `../sandbox/<task>-<stamp>/` | The worktree, on branch `agent/<task>-<stamp>` (set `SANDBOX_ROOT` to move it) |
| `<worktree>/.agent/base` | The commit the agent started from |
| `<worktree>/.agent/result.json` | Goose's output for the run |
| `../sandbox/patches/<task>-<stamp>/` | The agent's change, one patch file per commit since the base; no folder if nothing changed |
| Goose's `sessions.db` | Every message and tool call; under `$GOOSE_PATH_ROOT/data/sessions/` if you set a root |

Keep the session database: it is the episode's audit log, so never run
Goose with `--no-session`. Remove a worktree when you are done with it:

```bash
git worktree remove ../sandbox/<task>-<stamp>
git branch -D agent/<task>-<stamp>
```

## The class F run (Listing 9-13)

```bash
.venv/bin/python -u -m scoreboard.run_class_f --tag ch09f-<date> \
  --runs 3 --arms ch09 ch09_bare --models gemma4-12b-capped
.venv/bin/python -m scoreboard.report \
  --questions scoreboard/tasks_f.yaml \
  --episodes scoreboard/results/episodes_ch09f-<date>.jsonl \
  --out scoreboard/results/scoreboard_ch09f-<date>.json
```

The drilled tasks also need `ch09_coding_agents.drill_server` on port
8766. The runner puts each worktree under `$OPSPULSE_SANDBOX_ROOT` (the
system temp folder if unset), outside the repository. After grading it
copies `.agent/` and the patch into
`scoreboard/results/listings_<tag>/` and removes the worktree and its
branch; the Goose sessions stay in `listings_<tag>/goose/`.

After a harness fix, regrade saved episodes without the model: each
patch is applied to the episode's own base commit with the fixed files,
then verify and the grade run again. The originals stay untouched; the
result goes to `episodes_<tag>.regrade.jsonl`.

```bash
.venv/bin/python -m scoreboard.regrade_class_f --tag ch09f-<date> \
  --episodes <task>-<stamp> ...
```

One caveat: time episodes only while nothing else uses Ollama. A second
client on the same server makes Goose wait on its 10-minute request
timeout, and the timing is no longer the agent's.
