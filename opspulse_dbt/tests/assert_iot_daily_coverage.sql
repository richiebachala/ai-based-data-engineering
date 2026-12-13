-- Completeness: every day of June 2026 has telemetry. Returns the days
-- that have none.
select d.day
from unnest(sequence(date '2026-06-01', date '2026-06-30',
                     interval '1' day)) as d(day)
left join (
    select distinct cast(event_timestamp as date) as day
    from {{ source('raw', 'iot_telemetry') }}
    where event_timestamp is not null
) t on t.day = d.day
where t.day is null
