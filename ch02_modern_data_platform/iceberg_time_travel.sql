-- Chapter 2 Listings 2-2 and 2-3: snapshots and schema evolution on a
-- scratch Iceberg table. The shared raw tables stay untouched.
-- Run: trino --server localhost:8080 --catalog opspulse --user demo
--      -f ch02_modern_data_platform/iceberg_time_travel.sql
-- Snapshot IDs are generated at write time; paste the first ID into
-- the FOR VERSION AS OF queries (Listing 2-3 in the chapter).

CREATE SCHEMA IF NOT EXISTS opspulse.sandbox;

DROP TABLE IF EXISTS opspulse.sandbox.telemetry;

CREATE TABLE opspulse.sandbox.telemetry AS
SELECT * FROM opspulse.raw.iot_telemetry
WHERE event_timestamp IS NULL
   OR event_timestamp < TIMESTAMP '2026-06-01 00:00:00';

INSERT INTO opspulse.sandbox.telemetry
SELECT * FROM opspulse.raw.iot_telemetry
WHERE event_timestamp >= TIMESTAMP '2026-06-01 00:00:00';

SELECT snapshot_id, committed_at, operation,
       summary['added-records'] AS added
FROM opspulse.sandbox."telemetry$snapshots"
ORDER BY committed_at;

ALTER TABLE opspulse.sandbox.telemetry ADD COLUMN firmware varchar;

SELECT count(*) AS events, count(firmware) AS with_firmware
FROM opspulse.sandbox.telemetry;

SELECT snapshot_id, committed_at, operation
FROM opspulse.sandbox."telemetry$snapshots"
ORDER BY committed_at;
