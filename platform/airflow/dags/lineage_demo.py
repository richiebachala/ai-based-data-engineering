"""Rebuild one small mart through Trino so OpenLineage has something to say.

The OpenLineage provider parses the SQL of each task and reports the
input and output tables with the START / COMPLETE events it posts to the
receiver in platform/receivers/lineage_receiver.py.
"""
from datetime import datetime

from airflow.providers.common.sql.operators.sql import (
    SQLExecuteQueryOperator,
)
from airflow.sdk import DAG

with DAG(
    dag_id="lineage_demo",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    tags=["opspulse"],
):
    drop = SQLExecuteQueryOperator(
        task_id="drop_mart",
        conn_id="trino_default",
        sql="DROP TABLE IF EXISTS opspulse.marts.customers_by_region",
    )
    build = SQLExecuteQueryOperator(
        task_id="build_mart",
        conn_id="trino_default",
        sql="""
            CREATE TABLE opspulse.marts.customers_by_region AS
            SELECT region, count(*) AS customers
            FROM opspulse.raw.erp_customers
            GROUP BY region
        """,
    )
    drop >> build
