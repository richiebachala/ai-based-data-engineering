-- ch13_gov/policies.sql
CREATE SCHEMA IF NOT EXISTS governance;
CREATE TABLE IF NOT EXISTS governance.policies (
    policy_id   text PRIMARY KEY,
    principal   text NOT NULL,
    catalog     text NOT NULL DEFAULT 'opspulse',
    schema_name text NOT NULL,
    table_name  text NOT NULL,
    privilege   text NOT NULL DEFAULT 'SELECT',
    row_filter  text,
    col_name    text,
    col_mask    text,
    reason      text NOT NULL
);
-- No priority column: the generator orders the rules (Listing 13-2).

INSERT INTO governance.policies (
    policy_id, principal, schema_name, table_name,
    privilege, col_name, col_mask, reason)
VALUES
    ('mask-email-analyst', 'agent-scoreboard', 'raw',
     'erp_customers', 'SELECT', 'contact_email', 'CAST(NULL AS varchar)',
     'personal data; Ch7 BLOCKED set is the MCP copy');
