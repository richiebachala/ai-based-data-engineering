select ticket_id, customer_id, created_at, priority, status, channel,
       subject, body
from {{ source('raw', 'support_tickets') }}
