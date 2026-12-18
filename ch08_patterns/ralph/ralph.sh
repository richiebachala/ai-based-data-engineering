#!/usr/bin/env bash
# ch08_patterns/ralph/ralph.sh: one fresh session per iteration.
# Run it in a scratch worktree: git worktree add ../ralph-scratch
set -euo pipefail
STATE=ch08_patterns/ralph/columns.txt
for i in $(seq 1 "${MAX_ITER:-30}"); do
  grep -q '^open ' "$STATE" || { echo "done after $((i - 1))"; break; }
  .venv/bin/python -m ch08_patterns.ralph.step \
    >> ch08_patterns/ralph/usage.jsonl
  (cd opspulse_dbt && ../.venv-dbt/bin/dbt --quiet parse)
  git add -A && git commit -qm "ralph: iteration $i"
done
