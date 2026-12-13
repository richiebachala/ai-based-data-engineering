-- One Postgres for the whole platform.
--   polaris  : the Polaris metastore (Polaris creates its own tables)
--   opspulse : platform data -- lineage, governance policies, context
--              graph, vectors, agent memory, traces, scoreboard results
CREATE DATABASE polaris;
\connect polaris
CREATE SCHEMA IF NOT EXISTS polaris_schema;

\connect opspulse
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS lineage;
CREATE SCHEMA IF NOT EXISTS governance;
CREATE SCHEMA IF NOT EXISTS context;
CREATE SCHEMA IF NOT EXISTS traces;
CREATE SCHEMA IF NOT EXISTS scoreboard;
