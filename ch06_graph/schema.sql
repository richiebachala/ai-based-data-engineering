CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS graph;

CREATE TABLE IF NOT EXISTS graph.nodes (
    id          text PRIMARY KEY,      -- kind.name: metric.active_customers
    kind        text NOT NULL,
    name        text NOT NULL,
    description text NOT NULL DEFAULT '',
    attrs       jsonb NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS graph.edges (
    src      text NOT NULL REFERENCES graph.nodes ON DELETE CASCADE,
    relation text NOT NULL,
    dst      text NOT NULL REFERENCES graph.nodes ON DELETE CASCADE,
    source   text NOT NULL DEFAULT 'manifest',   -- manifest, test, llm
    attrs    jsonb NOT NULL DEFAULT '{}',
    PRIMARY KEY (src, relation, dst, source)
);
CREATE INDEX IF NOT EXISTS edges_dst ON graph.edges (dst, relation);

-- What breaks if a node goes: one row per (upstream, downstream) step.
CREATE OR REPLACE VIEW graph.impact AS
    SELECT dst AS up, src AS down, relation FROM graph.edges
    WHERE relation = 'BUILT_FROM' AND source <> 'llm'
    UNION ALL
    SELECT src, dst, relation FROM graph.edges
    WHERE relation = 'CONSUMED_BY' AND source <> 'llm';
