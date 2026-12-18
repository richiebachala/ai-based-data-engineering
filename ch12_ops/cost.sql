-- ch12_ops/cost.sql: same formula as report.py (all usage / n_correct)
-- DuckDB over the OpenAI-path jsonl. No Postgres episodes table.
WITH ep AS (
  SELECT "pass" AS passed,
         coalesce((usage).prompt, 0)
           + coalesce((usage).completion, 0) AS tokens,
         seconds
  FROM read_json_auto(
    'scoreboard/results/episodes_ch05r-2026-12-14.jsonl')
)
SELECT count(*) FILTER (WHERE passed) AS correct,
       round(sum(tokens) * 1.0
             / nullif(count(*) FILTER (WHERE passed), 0))
         AS tokens_per_correct,
       round(sum(seconds)
             / nullif(count(*) FILTER (WHERE passed), 0), 1)
         AS seconds_per_correct
FROM ep;

-- Once wrap_episode.py stores trace_id on the jsonl:
-- WITH chat AS (
--   SELECT trace_id,
--          sum((attributes->>'gen_ai.usage.input_tokens')::int
--            + (attributes->>'gen_ai.usage.output_tokens')::int) AS tokens,
--          extract(epoch FROM max(end_time) - min(start_time)) AS seconds
--   FROM traces.spans
--   WHERE attributes->>'gen_ai.operation.name' = 'chat'
--   GROUP BY 1
-- )
-- join that to the jsonl on trace_id and keep the same division.
