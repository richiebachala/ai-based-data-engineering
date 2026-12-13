-- The ~4% NULL event_timestamp rows are kept here and dropped by the
-- product-analytics definition, which is part of why it diverges.
select event_id, device_id, customer_id, metric, value,
       event_timestamp,
       cast(event_timestamp as date) as event_date
from {{ source('raw', 'iot_telemetry') }}
