-- Freshness: the newest telemetry day must be the day OpsPulse "is" at
-- (AS_OF = 2026-06-30). Returns one row, and fails, when it is older.
select max(cast(event_timestamp as date)) as latest_day
from {{ source('raw', 'iot_telemetry') }}
having max(cast(event_timestamp as date)) < date '2026-06-30'
