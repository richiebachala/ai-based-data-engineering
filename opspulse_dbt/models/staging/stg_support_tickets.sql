select ticket_id, customer_id, created_at, priority, status, channel
from {{ source('raw', 'support_tickets') }}
