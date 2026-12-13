-- Governance: free text must not hold a customer's contact email.
-- Returns the tickets whose body contains their own customer's email.
select t.ticket_id, t.customer_id
from {{ source('raw', 'support_tickets') }} t
join {{ source('raw', 'erp_customers') }} c on c.customer_id = t.customer_id
where strpos(t.body, c.contact_email) > 0
