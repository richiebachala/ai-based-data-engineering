select customer_id, region, segment, created_at
from {{ ref('stg_erp_customers') }}
