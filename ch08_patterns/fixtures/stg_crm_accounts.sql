-- Scratch model for Chapter 8. Copied into opspulse_dbt only for the
-- evaluator-optimizer run; never committed there.
select customer_id, tier, account_owner
from {{ source('raw', 'crm_accounts') }}
