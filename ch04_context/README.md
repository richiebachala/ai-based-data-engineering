# Chapter 4: Context Engineering
# Book: AI-Based Data Engineering (Packt)

Runs on the platform built so far (Trino over Iceberg in Polaris, Postgres,
dbt Core with MetricFlow, Gemma 4 12B on Ollama); nothing new runs in a
container. PydanticAI and `psycopg` come from `requirements-v2.txt` in `.venv`:

```bash
.venv/bin/pip install -r requirements-v2.txt
```

Set `OLLAMA_CONTEXT_LENGTH` to 32,768 (Listing 1-2). On machines with less
than 24 GiB of GPU memory Ollama defaults to 4,096 tokens and silently drops
the oldest messages in a multi-turn tool conversation.

## Files

| File | Description |
|------|-------------|
| `prompt.py` | Listing 4-1: a prompt as a spec with four parts (Persona, Task, Context, Format) that you can review, diff and test |
| `typed_output.py` | Listings 4-2 and 4-3: the `MetricAnswer` Pydantic model and a call through Ollama's `json_schema` response format with the plain OpenAI client. No tool, so `value` is the model's guess |
| `typed_agent.py` | Listing 4-4: the same answer through PydanticAI, with `run_sql` as a tool and a read-only check as the third validation layer |
| `dbt_context.py` | Listing 4-7: reads a node's descriptions and tests from dbt's `manifest.json` |
| `memory.py` | Section 4.6, Listing 4-11: episodic memory in one Postgres table (`context.agent_memory`), recalled with SQL |
| `tests/` | `test_prompt.py`: unit tests for the prompt builder (`python -m unittest discover -s ch04_context/tests -t .`); `test_typed_agent.py`: a planted `DELETE` is retried once (pytest) |

Listings 4-5, 4-8, 4-9 (catalog listing, context packer, `search_catalog`)
are in `scoreboard/context.py`; 4-6 adds dbt descriptions in `opspulse_dbt/`.
The repository's `search_catalog` also hides objects that later chapters add.
Listings 4-10 (one padding size) and 4-12 (the full `ch04` run) are commands.

## What the chapter builds

- **A prompt is a spec:** four parts as one object, so prompts get reviewed
  like code.
- **Typed outputs on an open model:** one Pydantic definition is the
  constraint, the validator and the Python type; Ollama enforces the schema
  and a business rule is the third layer.
- **Context from the platform:** Trino's schema and dbt's manifest
  (`data_tests:` needs dbt 1.8+; test inputs nest under `arguments:` from
  1.10.5), packed under a budget by priority.
- **Just-in-time context:** a `search_catalog` tool for everything the
  packed context leaves out.
- **Context rot, measured:** ten class A questions, three runs, at no
  padding, 8,000, 16,000 and 28,000 tokens of padding.
- **Memory in Postgres:** episodic memory in one table; procedural memory
  becomes Agent Skills for the coding agent.
- **Scoreboard level:** `ch04` in `scoreboard/levels.yaml` adds the packed
  catalog context (about 850 tokens) and `search_catalog`. The agent stays
  at L0.
