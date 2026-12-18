WITH RECURSIVE walk (id, expand, depth) AS (
    SELECT e.src, n.kind = 'model', 1            -- the column's users
    FROM graph.edges e JOIN graph.nodes n ON n.id = e.src
    WHERE e.relation = 'USES_COLUMN' AND e.dst = %(column)s
      AND e.source <> 'llm'
  UNION ALL
    SELECT i.down, true, w.depth + 1             -- what is built on them
    FROM walk w JOIN graph.impact i ON i.up = w.id
    WHERE w.expand AND w.depth < 8
) CYCLE id SET is_cycle USING path
SELECT DISTINCT n.kind || '.' || n.name AS hit, w.path
FROM walk w JOIN graph.nodes n ON n.id = w.id
WHERE NOT w.is_cycle
ORDER BY hit;
