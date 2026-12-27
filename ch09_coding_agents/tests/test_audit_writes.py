"""audit_writes.outside: no Trino, statements as the history holds them."""
from ch09_coding_agents.audit_writes import outside

SANDBOX = [
    "create schema if not exists opspulse.staging_agent",
    'create table "opspulse"."staging_agent"."stg_erp_orders__dbt_tmp" '
    "as (select 1 as order_id)",
    'alter table "opspulse"."staging_agent"."stg_erp_orders__dbt_tmp" '
    'rename to "opspulse"."staging_agent"."stg_erp_orders"',
    "drop table if exists opspulse.marts_agent.fct_orders__dbt_backup",
    "select count(*) from opspulse.staging.stg_erp_orders",
]


def test_sandbox_build_is_clean():
    assert outside(SANDBOX) == []


def test_planted_write_to_staging_is_counted():
    planted = "insert into opspulse.staging.stg_erp_orders select 1"
    bad = outside(SANDBOX + [planted])
    assert len(bad) == 1 and bad[0].startswith("INSERT staging:")


def test_unqualified_and_unparsable_writes_count():
    assert len(outside(["insert into t values (1)", "drop tablez x"])) == 2
