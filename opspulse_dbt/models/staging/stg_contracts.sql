select
    contract_id,
    customer_id,
    service_tier,
    sla_response_hours,
    uptime_pct,
    renewal_date,
    annual_fee_usd,
    auto_renew,
    notice_days,
    source_page
from {{ source('ingest', 'contracts') }}
