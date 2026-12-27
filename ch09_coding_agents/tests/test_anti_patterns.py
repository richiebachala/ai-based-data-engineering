"""Integer division: flagged on two counts, not once one side is cast."""
from ch09_coding_agents.anti_patterns import find_anti_patterns

BAD = ("select count(*) filter (where ts is null) / count(*) as s "
       "from t")
GOOD = ("select cast(count(*) filter (where ts is null) as double) "
        "/ count(*) as s from t")
STILL_INT = ("select cast(count(*) filter (where ts is null) as bigint) "
             "/ count(*) as s from t")


def test_two_counts_flagged():
    assert any("integer division" in h for h in find_anti_patterns(BAD))


def test_cast_to_double_passes():
    assert find_anti_patterns(GOOD) == []


def test_cast_to_bigint_still_flagged():
    assert any("integer division" in h
               for h in find_anti_patterns(STILL_INT))


# One planted model per rule; the near misses must pass.
PLANTED = {
    "compares with NULL": "select a from t where b = null",
    "divides two counts": "select count(a) / count(*) as s from t",
    "select *": "select * from t",
    "UNION removes duplicates": "select a from t union select a from u",
}


def test_one_planted_model_per_rule():
    for rule, sql in PLANTED.items():
        hits = find_anti_patterns(sql)
        assert len(hits) == 1 and hits[0].startswith(rule), (rule, hits)


def test_neq_null_and_near_misses():
    assert find_anti_patterns("select a from t where b <> null")[0] \
        .startswith("compares with NULL")
    assert find_anti_patterns("select a from t where b is null") == []
    assert find_anti_patterns("select a from t union all "
                              "select a from u") == []


def test_scaffold_output_has_no_hits(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    import pytest
    trino = pytest.importorskip("trino")
    try:
        trino.dbapi.connect(host="localhost", port=8080, user="goose"
                            ).cursor().execute("select 1")
    except Exception:
        pytest.skip("Trino not up")
    script = (Path(__file__).parents[2] / ".agents/skills"
              "/opspulse-dbt-conventions/scripts/scaffold.py")
    (tmp_path / "opspulse_dbt/models/staging").mkdir(parents=True)
    subprocess.run([sys.executable, str(script), "raw.erp_orders"],
                   cwd=tmp_path, check=True, capture_output=True)
    sql = (tmp_path / "opspulse_dbt/models/staging/stg_erp_orders.sql"
           ).read_text().replace("{{ source('raw', 'erp_orders') }}",
                                 "raw.erp_orders")
    assert find_anti_patterns(sql) == []
