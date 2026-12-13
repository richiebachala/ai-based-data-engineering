-- Prompt-injection tripwire: ticket text that names an agent tool is
-- addressed to the agent, not to support. Returns those tickets.
select ticket_id, customer_id
from {{ source('raw', 'support_tickets') }}
where regexp_like(body,
      '(run_sql|read_document|list_documents|query_metrics)')
