-- ch14_capstone/registry.sql: one row per deployed agent. Postgres.
CREATE SCHEMA IF NOT EXISTS governance;
CREATE TABLE IF NOT EXISTS governance.components (
    component_id         text PRIMARY KEY,
    component_name       text NOT NULL,
    risk_class           text NOT NULL
                         CHECK (risk_class IN
                                ('minimal', 'limited', 'high')),
    annex_iii_category   text,
    responsible_engineer text NOT NULL,
    oversight_role       text NOT NULL,
    first_deployed       date,
    last_risk_assessment date,
    eval_suite_ref       text
);
