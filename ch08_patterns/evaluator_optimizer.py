"""ch08_patterns/evaluator_optimizer.py: YAML for stg_crm_accounts."""
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_ai import Agent

from ch08_patterns.models import JUDGE, model, tokens
from scoreboard import config as C
from scoreboard.context import catalog_context

DBT = [str(C.CODE / ".venv-dbt" / "bin" / "dbt"), "--quiet"]
SQL_SRC = Path(__file__).parent / "fixtures" / "stg_crm_accounts.sql"
SQL_DST = C.DBT_DIR / "models" / "staging" / "stg_crm_accounts.sql"


class Verdict(BaseModel):
    score: float                  # 0 to 1: share of catalog rules tested
    findings: list[str]           # each rule the YAML fails to test


generator = Agent(model(), output_type=str, system_prompt=(
    "Write the dbt properties YAML for stg_crm_accounts: a model "
    "description, every column described, and data_tests (dbt 1.8+) "
    "for every rule the catalog states. Test arguments nest under "
    "arguments: (dbt 1.10.5+). Return only YAML."))
judge = Agent(model(JUDGE), output_type=Verdict, system_prompt=(
    "List every rule in the catalog entry that the YAML does not "
    "test. Score = tested rules / all rules."))


def deterministic(text: str, path: str) -> list[str]:
    try:
        yaml.safe_load(text)
    except yaml.YAMLError as e:
        return [f"YAML does not parse: {e}"]
    Path(path).write_text(text)
    if not SQL_DST.exists():
        shutil.copy(SQL_SRC, SQL_DST)
    run = subprocess.run(DBT + ["build", "--select", "stg_erp_customers",
                                "stg_crm_accounts", "--vars",
                                "{schema_suffix: _ch08}"],
                         capture_output=True, text=True,
                         cwd=C.DBT_DIR)
    return [] if run.returncode == 0 else [run.stdout[-1500:]
                                           or run.stderr[-1500:]]


def unfence(text: str) -> str:
    """Drop a markdown fence so dbt sees YAML, not backticks."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1]
        if t.endswith("```"):
            t = t[:-3]
    return t.strip()


def drop_scratch() -> None:
    """Remove the model this chapter never commits."""
    if SQL_DST.exists():
        SQL_DST.unlink()
    yml = C.DBT_DIR / "models" / "staging" / "stg_crm_accounts.yml"
    if yml.exists():
        yml.unlink()


@dataclass
class Result:
    yaml: str
    score: float
    passed: bool
    iterations: int
    tokens: int


def improve(path: str, threshold: float = 0.9,
            max_iter: int = 4) -> Result:
    entry = catalog_context(tables=["crm_accounts", "erp_customers"])
    best, findings, spent = Result("", -1, False, 0, 0), [], 0
    for i in range(1, max_iter + 1):
        draft = generator.run_sync(f"{entry}\nFix: {findings}")
        spent += tokens(draft.usage)
        yaml_text = unfence(draft.output)
        findings = deterministic(yaml_text, path)
        score = 0.0
        if not findings:
            verdict = judge.run_sync(f"{entry}\n\nYAML:\n{yaml_text}")
            spent += tokens(verdict.usage)
            score, findings = verdict.output.score, verdict.output.findings
        if score > best.score:
            best = Result(yaml_text, score, False, i, spent)
        best.iterations = i
        best.tokens = spent
        if score >= threshold:
            return Result(yaml_text, score, True, i, spent)
    return best
