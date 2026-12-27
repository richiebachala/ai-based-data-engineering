"""test_gen.py rules, and dbt parses the YAML they produce."""
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from ch09_coding_agents import test_gen as tg

CODE = Path(__file__).resolve().parents[2]
DBT = CODE / ".venv-dbt" / "bin" / "dbt"

PROFILE = [
    {"name": "order_id", "rows": 3, "distinct": 3, "null_pct": 0.0,
     "values": [1, 2, 3]},
    {"name": "status", "rows": 3, "distinct": 2, "null_pct": 0.0,
     "values": ["PAID", "OPEN"]},
    {"name": "event_ts", "rows": 3, "distinct": 2, "null_pct": 33.33,
     "values": []},
]


def test_rules():
    assert tg.tests_for(PROFILE[0])[:2] == ["not_null", "unique"]
    assert tg.tests_for(PROFILE[1]) == ["not_null", {"accepted_values": {
        "arguments": {"values": ["OPEN", "PAID"]}}}]
    assert tg.tests_for(PROFILE[2]) == []   # nulls: a person decides
    assert [c["name"] for c in tg.columns_yaml(PROFILE)] == ["order_id",
                                                          "status"]


@pytest.mark.skipif(not DBT.exists(), reason="needs .venv-dbt")
def test_dbt_parses_generated_yaml(tmp_path):
    proj = tmp_path / "p"
    (proj / "models").mkdir(parents=True)
    (proj / "dbt_project.yml").write_text(
        "name: tg\nversion: '1.0'\nprofile: tg\n")
    (proj / "profiles.yml").write_text(
        "tg:\n  target: t\n  outputs:\n    t:\n      type: trino\n"
        "      method: none\n      user: x\n      host: localhost\n"
        "      port: 1\n      database: d\n      schema: s\n"
        "      threads: 1\n")
    (proj / "models" / "m.sql").write_text(
        "select 1 as order_id, 'PAID' as status\n")
    (proj / "models" / "m.yml").write_text(yaml.safe_dump(
        {"version": 2, "models": [{"name": "m",
                                   "columns": tg.columns_yaml(PROFILE)}]}))
    r = subprocess.run([str(DBT), "parse", "--no-partial-parse",
                        "--profiles-dir", str(proj)], cwd=proj,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    shutil.rmtree(proj / "target", ignore_errors=True)
