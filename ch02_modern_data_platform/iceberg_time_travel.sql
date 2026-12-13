-- Chapter 2: The Modern Stack — Data + AI + Control Plane
-- Section: 2.2 Open formats and interoperability: Iceberg, Horizon Catalog,
-- and Unity Catalog
-- Book: AI-Based Data Engineering (Packt)
--
-- Every block mirrors a listing in the chapter. Blocks 2a and 5b are Spark
-- SQL and run in the engine that owns the externally managed table; the
-- rest are Snowflake SQL. AT (VERSION => ...) is a Snowflake preview
-- feature at the time of writing.


-- ============================================================
-- 1. Snowflake-managed Iceberg table governed by Horizon Catalog
-- ============================================================
-- Snowflake-native Iceberg table governed by Horizon Catalog
-- Standard for tables consumed only through Snowflake
CREATE OR REPLACE ICEBERG TABLE opspu_fct_calibration (
    device_id       VARCHAR
        COMMENT 'Unique device identifier. Joins to dim_devices.',
    event_time      TIMESTAMP_NTZ
        COMMENT 'Event timestamp in UTC. ±30s tolerance due to device clock drift.',
    signal_value    FLOAT
        COMMENT 'Raw sensor reading. Units depend on device_class.',
    is_anomaly      BOOLEAN
        COMMENT 'True if signal_value exceeds 2-sigma threshold for device class.',
    ingested_at     TIMESTAMP_NTZ
        COMMENT 'Timestamp when record entered the platform. Set by Snowpipe.'
)
    EXTERNAL_VOLUME = 'opspu_s3_vol'
    BASE_LOCATION   = 'calibration/';


-- ============================================================
-- 2a. Cross-engine table: created by the Spark job that owns it (Spark SQL)
-- ============================================================
-- Spark SQL, run by the Databricks job that owns the table.
-- Catalog: Snowflake Open Catalog (Apache Polaris), Iceberg REST API.
CREATE TABLE opspu.raw.opspu_iot_telemetry (
    device_id       STRING
        COMMENT 'Unique device identifier. Joins to dim_devices.',
    event_time      TIMESTAMP_NTZ
        COMMENT 'Event timestamp in UTC. ±30s device clock drift.',
    event_type      STRING
        COMMENT 'heartbeat, anomaly, threshold_breach, config_update.',
    signal_value    FLOAT
        COMMENT 'Raw sensor reading. Units depend on device_class.',
    region_code     STRING
        COMMENT 'ISO 3166-1 alpha-2 region where device is deployed.',
    is_anomaly      BOOLEAN
        COMMENT 'True if signal_value exceeds 2-sigma for device class.',
    ingested_at     TIMESTAMP_NTZ
        COMMENT 'Set by the Spark Structured Streaming job at write time.'
) USING iceberg;


-- ============================================================
-- 2b. Snowflake reference to the Open Catalog table (externally managed)
-- ============================================================
-- Snowflake: externally managed Iceberg table, read through Open Catalog
CREATE OR REPLACE ICEBERG TABLE opspu_iot_telemetry
    EXTERNAL_VOLUME    = 'opspu_s3_vol'
    CATALOG            = 'polaris_prod'
    CATALOG_NAMESPACE  = 'raw'
    CATALOG_TABLE_NAME = 'opspu_iot_telemetry'
    AUTO_REFRESH       = TRUE;


-- ============================================================
-- 3. Current schema for AI agent context, plus the snapshot list
-- ============================================================
-- Snowflake: retrieve current column schema for the Iceberg table
-- Compare against a prior snapshot to detect schema drift.
-- Access History and SHOW TERSE COLUMNS provide the live schema;
-- use dbt column-level lineage or OpenLineage events for historical diffs.
SELECT
    column_name,
    data_type,
    is_nullable,
    comment
FROM information_schema.columns
WHERE table_schema = 'RAW'
  AND table_name   = 'OPSPU_IOT_TELEMETRY'
ORDER BY ordinal_position;

-- To list the table's Iceberg snapshots (version IDs and commit times):
-- SELECT version_id, version_created_at
-- FROM TABLE(INFORMATION_SCHEMA.GET_TABLE_VERSIONS(
--     'OPSPU.RAW.OPSPU_IOT_TELEMETRY'));
-- (Spark and Trino expose the same list as the opspu_iot_telemetry
-- $snapshots metadata table; Snowflake uses the function above.)


-- ============================================================
-- 4. Time travel by timestamp (debugging an agent's operating context)
-- ============================================================
-- Snowflake: query the IoT telemetry table as of a specific timestamp
-- Useful for debugging: reproduce the exact data state an agent operated on
SELECT
    device_id,
    event_time,
    signal_value,
    is_anomaly
FROM opspu_iot_telemetry
AT (TIMESTAMP => '2025-03-12 08:00:00'::TIMESTAMP_TZ)
WHERE region_code = 'EMEA'
LIMIT 100;


-- ============================================================
-- 5. Time travel by snapshot ID (reproducible ML training datasets)
-- ============================================================
SELECT COUNT(*), AVG(signal_value)
FROM opspu_iot_telemetry
AT (VERSION => 4561392989987334174);


-- ============================================================
-- 5b. Tag the training snapshot so expiry cannot delete it (Spark SQL)
-- ============================================================
-- Spark SQL (the engine that owns the externally managed table)
ALTER TABLE opspu.raw.opspu_iot_telemetry
  CREATE TAG ml_train_2025_03_01
  AS OF VERSION 4561392989987334174
  RETAIN 365 DAYS;


-- ============================================================
-- 6. Catalog query: the first call in an agent's tool chain
-- ============================================================
-- Snowflake: programmatic catalog query, the first call in an AI agent's
-- tool chain. Schema, owner, and privacy classification for one table.
SELECT
    c.column_name,
    c.data_type,
    c.is_nullable,
    c.comment            AS column_description,
    t.table_owner        AS owner,
    tr.tag_value         AS pii_classification
FROM information_schema.columns AS c
JOIN information_schema.tables AS t
  ON  t.table_schema = c.table_schema
  AND t.table_name   = c.table_name
LEFT JOIN TABLE(
    information_schema.tag_references_all_columns(
        'OPSPU.MARTS.FCT_INVENTORY_EXPOSURE', 'table')) AS tr
  ON  tr.column_name = c.column_name
  AND tr.tag_name    = 'PRIVACY_CATEGORY'
WHERE c.table_schema = 'MARTS'
  AND c.table_name   = 'FCT_INVENTORY_EXPOSURE'
ORDER BY c.ordinal_position;
