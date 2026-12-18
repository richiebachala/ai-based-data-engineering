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
  export OPSPULSE_RAW_SCHEMA="$DRILL_SCHEMA"  # in no file the agent edits
fi
mkdir -p .agent && echo "$base" > .agent/base
goose run --recipe "ch09_coding_agents/tasks/${task}.yaml" \
  --max-turns 40 --output-format json > .agent/result.json || true
git add -A -- . ':!.agent' || true
git commit -qm "agent: ${task}" >/dev/null || true   # no-op if unchanged
if [ "$(git rev-parse HEAD)" != "$base" ]; then   # every commit since base
  git format-patch "$base" -o "../patches/${task}-${stamp}" >/dev/null
fi
echo "$dir"
