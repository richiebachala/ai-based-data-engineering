"""platform/airflow/dags/opspulse_iot_daily.py: check, then build.
The checks are the SQL of the dbt tests the late_partition drill
fails. Retries follow the freshness runbook: up to 3."""
from datetime import datetime, timedelta

from airflow.providers.common.sql.operators.sql import (
    SQLCheckOperator, SQLExecuteQueryOperator,
)
from airflow.sdk import DAG, Param

AS_OF = "2026-06-30"   # the day OpsPulse "is" at, as in the dbt test
SRC = "opspulse.{{ params.namespace }}.iot_telemetry"
MART = "opspulse.marts_{{ params.namespace }}.telemetry_daily"

with DAG(
    dag_id="opspulse_iot_daily",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    params={"namespace": Param("raw_drill", type="string")},
    default_args={"conn_id": "trino_default", "retries": 3,
                  "retry_delay": timedelta(minutes=2)},
    tags=["opspulse", "ch11"],
):
    fresh = SQLCheckOperator(task_id="check_freshness", sql=f"""
        SELECT max(CAST(event_timestamp AS date)) >= DATE '{AS_OF}'
        FROM {SRC}""")
    covered = SQLCheckOperator(task_id="check_daily_coverage", sql=f"""
        SELECT count(*) = 0
        FROM unnest(sequence(DATE '2026-06-01', DATE '{AS_OF}',
                             INTERVAL '1' DAY)) AS d(day)
        WHERE d.day NOT IN (
            SELECT DISTINCT CAST(event_timestamp AS date) FROM {SRC}
            WHERE event_timestamp IS NOT NULL)""")
    build = SQLExecuteQueryOperator(
        task_id="build_telemetry_daily", sql=f"""
        CREATE OR REPLACE TABLE {MART} AS
        SELECT CAST(event_timestamp AS date) AS event_date, device_id,
               count(*) AS events
        FROM {SRC} WHERE event_timestamp IS NOT NULL
        GROUP BY 1, 2""")
    [fresh, covered] >> build
