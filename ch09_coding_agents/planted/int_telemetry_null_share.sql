-- Planted for class F task f04: integer division, so the share is 0.
select count(*) filter (where event_timestamp is null) / count(*)
       as null_share
from {{ ref('stg_iot_telemetry') }}
