-- ch12_ops/drift.sql: starting windows, not SLOs
SELECT date_trunc('hour', start_time) AS hour,
       count(*) FILTER (
         WHERE status_code = 'STATUS_CODE_ERROR') AS errors,
       round(avg((attributes->>'gen_ai.usage.input_tokens')::int))
         AS mean_input_tokens
FROM traces.spans
WHERE start_time > now() - interval '24 hours'
GROUP BY 1
ORDER BY 1;
