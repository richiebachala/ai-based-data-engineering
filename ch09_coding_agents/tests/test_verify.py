"""verify.py stage 1 in a scratch repository: no dbt, no Trino."""
import os
import subprocess
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[2]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def scratch(tmp_path: Path) -> Path:
    repo = tmp_path / "wt"
    (repo / "opspulse_dbt/models").mkdir(parents=True)
    (repo / "opspulse_dbt/models/m.sql").write_text("select 1 as x\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit",
        "-qm", "base")
    (repo / ".agent").mkdir()
    (repo / ".agent/base").write_text(git(repo, "rev-parse", "HEAD"))
    (repo / ".agent/result.json").write_text("{}")
    return repo


def verify(repo: Path, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(CODE), "OPSPULSE_DBT": "false"}
    return subprocess.run(
        [sys.executable, "-m", "ch09_coding_agents.verify", *args],
        cwd=repo, env=env, capture_output=True, text=True)


def test_empty_change_fails_when_a_change_is_required(tmp_path):
    r = verify(scratch(tmp_path), "--require-change")
    assert r.returncode == 1
    assert r.stdout.startswith("FAIL paths: nothing changed")


def test_agent_folder_alone_is_not_a_change(tmp_path):
    repo = scratch(tmp_path)
    (repo / ".agent/last_failure.txt").write_text("old failure")
    r = verify(repo, "--require-change")
    assert r.stdout.startswith("FAIL paths: nothing changed")


def test_empty_change_without_the_flag_goes_on_to_parse(tmp_path):
    r = verify(scratch(tmp_path))   # OPSPULSE_DBT=false: parse fails
    assert r.stdout.startswith("FAIL parse")


def test_a_project_change_passes_stage_1(tmp_path):
    repo = scratch(tmp_path)
    (repo / "opspulse_dbt/models/m.sql").write_text("select 2 as x\n")
    r = verify(repo, "--require-change")
    assert r.stdout.startswith("FAIL parse")   # got past stage 1 and 2
