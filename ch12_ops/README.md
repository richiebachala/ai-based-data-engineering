# Chapter 12: Inference, Observability and Cost
# Book: AI-Based Data Engineering (Packt)

Adds the `ops` compose profile: an OpenTelemetry Collector (256 MiB, image
`otel/opentelemetry-collector-contrib:0.167.0`), a small Python receiver
(128 MiB) that writes spans to the shared Postgres, and LiteLLM (image
`ghcr.io/berriai/litellm:v1.114.2`, 1 GiB) as the OpenAI-compatible proxy in
front of Ollama on port 4000. LiteLLM refuses to start without a master key,
so put `LITELLM_MASTER_KEY=sk-` and a random string in `platform/.env`,
which Git ignores. Do not start `ops` while another scoreboard chain holds
Ollama. The collector config and receiver already live in `platform/otel/`
and `platform/receivers/otlp_receiver.py`.

## Files

| File | Description |
|------|-------------|
| `emit_span.py` | Listing 12-3: sends one synthetic agent/chat tree to the Collector (fixture token counts 1432 in, 187 out); run it only when the Collector is up |
| `wrap_episode.py` | Listing 12-4: fills usage and a `trace_id` on one episode; `tokens_from` is also used by `ch07_mcp/agent.py` |
| `cost.sql` | Listing 12-5: tokens per correct answer in DuckDB over the jsonl, the same formula as `report.py` |
| `litellm.yaml` | Listing 12-6: the proxy config the `ops` profile mounts (`opspulse-default` and `opspulse-escalate`) |
| `drift.sql` | Listing 12-7: hourly errors and mean input tokens from `traces.spans`; starting windows, not SLOs |
| `budget.py` | Listing 12-8: a daily token cap the model cannot raise, in the same units as the cost query |

Listings 12-1 and 12-2 (the Collector config and the `traces.spans` table)
are in `platform/`.

## What the chapter builds

- **Traces in Postgres:** every chat and tool call is a row in
  `traces.spans`, with attributes kept as JSONB.
- **Cost as a query:** tokens per correct answer, with the same formula as
  `report.py`; on the governed-metrics rerun it was 12,372 tokens and 69.3
  seconds per correct answer, from jsonl usage, not yet from spans.
- **Footprint:** with `ops` up and Airflow stopped, the three new containers
  held 1.02 GiB; the book runs the `ops` and `pipelines` profiles one at a
  time.
- **A routing proxy:** through LiteLLM the two models do not fit together on
  this laptop; an escalation unloads Gemma, and the way back costs about 13
  seconds.
- **Drift windows and a budget:** hourly error and input-token queries, and
  a token cap enforced outside the model.
- **Langfuse** is not in the path (it wants ClickHouse, Redis and object
  storage, about 16 GB extra); the default model stays Gemma 4 12B.
