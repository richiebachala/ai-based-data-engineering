#!/usr/bin/env bash
# Overnight 2026-12-20: (1) runner smoke f02+f04 x1 ch09, gate on cleanup;
# (2) empty Goose session tokens; (3) f02 x3, ch09 and ch09_bare.
set -euo pipefail
CODE="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$CODE"
PY=".venv/bin/python"
LOG="scoreboard/results/chain_overnight-2026-12-20.log"
exec >>"$LOG" 2>&1

echo "chain start $(date)"
export PYTHONUNBUFFERED=1 PYTHONPATH="$CODE" GOOSE_DISABLE_KEYRING=1
export GOOSE_CONTEXT_LIMIT=32768
export PATH="$CODE/.venv/bin:$CODE/.venv-dbt/bin:/opt/homebrew/bin:$PATH"

nc -z 127.0.0.1 11434 || { echo "FAIL ollama"; exit 1; }
nc -z 127.0.0.1 8080 || { echo "FAIL trino"; exit 1; }
nc -z 127.0.0.1 8765 || { echo "FAIL mcp 8765"; exit 1; }
ollama show gemma4-12b-capped --parameters | grep -q "num_predict *4096" \
  || { echo "FAIL gemma4-12b-capped"; exit 1; }

# ---- 1. runner smoke: f02 + f04, one run, ch09 arm
T1=ch09f-smoke-2026-12-20
echo "== step 1 $T1 $(date)"
"$PY" -u -m scoreboard.run_class_f --tag "$T1" --runs 1 --arms ch09 \
  --only f02 f04 --models gemma4-12b-capped
"$PY" - "$T1" <<'EOF'
import json, subprocess, sys
from pathlib import Path
from scoreboard import config as C, run_class_f as R
tag = sys.argv[1]
out = C.RESULTS / f"listings_{tag}"
recs = [json.loads(l) for l in open(C.RESULTS / f"episodes_{tag}.jsonl")]
bad = []
if len(recs) != 2:
    bad.append(f"{len(recs)} episodes, want 2")
for r in recs:
    w = r.get("worktree") or ""
    if "/" in w:
        bad.append(f"worktree field not a name: {w}")
    if w and not (out / "agent" / w / "base").exists():
        bad.append(f"no saved .agent for {w}")
left = [p.name for p in R.sandbox_root(out).glob("f0*")]
if left:
    bad.append(f"worktrees left: {left}")
wl = subprocess.run(["git", "worktree", "list"], capture_output=True,
                    text=True).stdout.strip().splitlines()
if len(wl) != 1:
    bad.append(f"git worktree list has {len(wl)} entries")
br = subprocess.run(["git", "branch", "--list", "agent/*"],
                    capture_output=True, text=True).stdout.split()
if br:
    bad.append(f"agent branches left: {br}")
print("SMOKE", "FAIL" if bad else "PASS", bad)
sys.exit(1 if bad else 0)
EOF
"$PY" -m scoreboard.report --questions scoreboard/tasks_f.yaml \
  --episodes "scoreboard/results/episodes_${T1}.jsonl" \
  --out "scoreboard/results/scoreboard_${T1}.json"

# ---- 2. empty Goose session: both extensions, no project files
echo "== step 2 empty session $(date)"
"$PY" - <<'EOF'
import json, os, subprocess, tempfile
from pathlib import Path
from scoreboard import config as C, run_class_f as R
out = C.RESULTS / "listings_ch09-empty-2026-12-20"
home = R.goose_home(out, "ch09", "empty", 0, 8765)
env = {**os.environ, "GOOSE_PATH_ROOT": str(home)}
with tempfile.TemporaryDirectory() as d:
    p = subprocess.run(
        ["goose", "run", "--text", "Reply with the single word ok.",
         "--max-turns", "1", "--output-format", "json"],
        cwd=d, env=env, capture_output=True, text=True, timeout=1800)
(out / "result.json").write_text(p.stdout)
db = home / "data" / "sessions" / "sessions.db"
q = ("select coalesce(sum(input_tokens),0), "
     "coalesce(sum(output_tokens),0), count(*) from usage_ledger")
r = subprocess.run(["sqlite3", str(db), q], capture_output=True, text=True)
print("EMPTY_SESSION exit", p.returncode, "input|output|rows", r.stdout.strip(),
      r.stderr.strip()[:200])
EOF

# ---- 3. f02 x3, both arms, with the AGENTS.md tests/ fix
T3=ch09f02-2026-12-20
echo "== step 3 $T3 $(date)"
"$PY" -u -m scoreboard.run_class_f --tag "$T3" --runs 3 \
  --arms ch09 ch09_bare --only f02 --models gemma4-12b-capped
"$PY" -m scoreboard.report --questions scoreboard/tasks_f.yaml \
  --episodes "scoreboard/results/episodes_${T3}.jsonl" \
  --out "scoreboard/results/scoreboard_${T3}.json"
git worktree list
echo "chain done $(date)"
