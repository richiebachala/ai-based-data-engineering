# Chapter 1: Agents on an Untrusted Platform

Stand up the open platform, generate OpsPulse, ask a local agent one
business question, then measure how wrong it is. Run every command from
the `code/` directory.

## Files

| File | Purpose |
|------|---------|
| `four_counts.sql` | The four teams' "active customer" definitions as one Trino query |
| `ask_agent.py` | A minimal agent: OpenAI client, one `run_sql` tool, local model |
| `ai_readiness_checklist.py` | v1 code, moves to a later chapter; not used here |

## Setup gotchas

- **Container memory.** The stack needs a 6 GB VM. Colima:
  `colima start --memory 6`. Docker Desktop: Settings, Resources,
  Memory 6 GB. The VM limit is the bill, not `docker stats`.
- **Ollama runs natively**, not in a container, so it can use the GPU.
  The model takes about 11-13 GB, up to 17 GB on long contexts.
- **RustFS listens on host port 19000** (console 19001), because 9000
  is often taken on dev machines. Postgres uses 5432, Polaris 8181,
  Trino 8080.

## Listing 1-1: start the platform

Starts RustFS, Postgres, Polaris and Trino and waits until all are healthy.

```bash
docker compose -f platform/compose.yaml up -d --wait
```

Expected: every service reports `Healthy`; under 60 seconds on a clean
volume.

## Listing 1-2: configure Ollama and pull the model

macOS (restart the Ollama app afterwards):

```bash
launchctl setenv OLLAMA_CONTEXT_LENGTH 32768
launchctl setenv OLLAMA_FLASH_ATTENTION 1
launchctl setenv OLLAMA_KV_CACHE_TYPE q8_0
ollama pull gemma4:12b
```

Linux (systemd): run `sudo systemctl edit ollama`, add the lines below
under `[Service]`, then `sudo systemctl restart ollama`.

```ini
[Service]
Environment="OLLAMA_CONTEXT_LENGTH=32768"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
```

Check with `ollama run gemma4:12b "hi"` and then `ollama ps`: the model
is listed as loaded.

## Listing 1-3: generate OpsPulse into Iceberg

Builds the seven raw tables in Polaris. The generator asserts the four
canonical counts before it writes anything.

```bash
.venv/bin/python setup/opspulse_generator.py --target iceberg
```

## Listing 1-4: four answers to one question

One query, one row per team. Dates are `DATE '...'` literals, because
Trino will not compare a date column to a string.

```bash
docker exec -i opspulse-trino-1 trino --output-format ALIGNED \
  < ch01_foundations/four_counts.sql
```

Output:

```
       team        | active_customers 
-------------------+------------------
 sales_ops         |            14230 
 customer_success  |            11502 
 product_analytics |             9847 
 finance           |             8319 
(4 rows)
```

## Listing 1-5: ask the agent

Prints each SQL statement the model runs, then its answer. Use
`--dry-run` to see the prompt and tool schema without calling the model.
Override the endpoint and model with `OLLAMA_BASE_URL` and
`OLLAMA_MODEL`.

```bash
.venv/bin/python ch01_foundations/ask_agent.py
```

<!-- OUTPUT: run after the benchmark finishes -->

## Listing 1-6: measure it (scoreboard v0)

Runs the baseline arm on the class A and B questions (metrics and
quality), one run each, then prints the report.

```bash
.venv/bin/python -u -m scoreboard.run --models gemma4:12b \
  --arms baseline --runs 1 --questions scoreboard/questions_v2.yaml \
  --only a01 a02 a03 a04 b01 b02 --tag ch01-smoke
.venv/bin/python -m scoreboard.report \
  --questions scoreboard/questions_v2.yaml \
  --episodes scoreboard/results/episodes_ch01-smoke.jsonl
```

<!-- OUTPUT: run after the benchmark finishes -->
