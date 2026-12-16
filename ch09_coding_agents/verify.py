"""ch09_coding_agents/verify.py: the agent's checks, cheapest first.
Exit 0 if every stage passes; else print the first failure, exit 1."""
import os
import subprocess
import sys
from pathlib import Path

from ch07_mcp.errors import TypedError
from ch09_coding_agents.anti_patterns import find_anti_patterns
from ch09_coding_agents.sqlcheck import check_model_sql

DBT = [os.environ.get("OPSPULSE_DBT", "dbt"), "--no-use-colors"]
SANDBOX = ["--target", "agent", "--vars", "{schema_suffix: _agent}"]
COMPILED = Path("opspulse_dbt/target/compiled/opspulse/models")
BASE = Path(".agent/base").read_text().strip()  # written by sandbox.sh
PROTECTED = ("opspulse_dbt/tests/", "opspulse_dbt/AGENTS.md", ".agents/")
ALLOWED = ("opspulse_dbt/", ".agent/")


def sh(*cmd, cwd="opspulse_dbt"):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def changed() -> list[str]:
    diff = sh("git", "diff", "--name-only", BASE, cwd=".").stdout
    new = sh("git", "ls-files", "--others", "--exclude-standard",
             cwd=".").stdout
    return sorted(set((diff + new).split()))


def fail(stage: str, detail: str) -> None:
    print(f"FAIL {stage}: {detail.strip()[-1500:]}")
    sys.exit(1)


files = changed()
bad = [f for f in files
       if f.startswith(PROTECTED) or not f.startswith(ALLOWED)]
if bad:
    fail("paths", f"protected or outside the project: {bad}")
models = [Path(f).stem for f in files
          if f.startswith("opspulse_dbt/models/") and f.endswith(".sql")]
if (r := sh(*DBT, "parse")).returncode:
    fail("parse", r.stdout)
if models and (r := sh(*DBT, "compile", "--select", *models,
                       *SANDBOX)).returncode:
    fail("compile", r.stdout)
for m in models:
    sql = next(COMPILED.rglob(f"{m}.sql")).read_text()
    try:
        check_model_sql(sql)
    except TypedError as e:
        fail("guard", f"{m}: {e}")
    if hits := find_anti_patterns(sql):
        fail("anti-patterns", f"{m}: {hits[0]}")
select = ["--select", *(f"{m}+" for m in models)] if models else []
if (r := sh(*DBT, "build", *select, *SANDBOX)).returncode:
    fail("build", r.stdout)
print(f"PASS {len(models)} model(s): " + ", ".join(models))
