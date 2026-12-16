#!/usr/bin/env bash
# ch09_coding_agents/sandbox.sh TASK: one episode in a fresh worktree.
set -euo pipefail
task="$1"; stamp="$(date +%Y%m%d-%H%M%S)"
root="${SANDBOX_ROOT:-../sandbox}"
branch="agent/${task}-${stamp}"; dir="${root}/${task}-${stamp}"
base="$(git rev-parse HEAD)"
git worktree add -q -b "$branch" "$dir" "$base"
cd "$dir"
if [ -n "${DRILL_SCHEMA:-}" ]; then   # drilled tasks: sources -> drill
  printf 'vars:\n  raw_schema: %s\n' "$DRILL_SCHEMA" \
    >> opspulse_dbt/dbt_project.yml
  git commit -qam "harness: sources read ${DRILL_SCHEMA}"
  base="$(git rev-parse HEAD)"
fi
mkdir -p .agent && echo "$base" > .agent/base
goose run --recipe "ch09_coding_agents/tasks/${task}.yaml" \
  --max-turns 40 --output-format json > .agent/result.json || true
git add -A -- . ':!.agent' && git commit -qm "agent: ${task}" || true
git format-patch -1 -o ../patches/ >/dev/null
echo "$dir"
