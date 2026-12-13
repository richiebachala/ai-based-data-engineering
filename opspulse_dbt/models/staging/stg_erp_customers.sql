select customer_id, customer_name, region, segment, created_at
from {{ source('raw', 'erp_customers') }}
