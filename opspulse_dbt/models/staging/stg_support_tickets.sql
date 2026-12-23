-- opspulse_dbt/models/staging/stg_support_tickets.sql
select
    ticket_id,
    customer_id,
    created_at,
    priority,
    status,
    channel,
    subject,
    body,
    regexp_like(lower(body), 'firmware')
      and regexp_like(lower(body), 'roll(ed|ing)?[ -]?back')
      as mentions_firmware_rollback
from {{ source('raw', 'support_tickets') }}
