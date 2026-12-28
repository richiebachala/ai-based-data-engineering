#!/usr/bin/env bash
# ch09_coding_agents/sandbox.sh TASK: one episode in a fresh worktree.
set -euo pipefail
task="$1"; stamp="$(date +%Y%m%d-%H%M%S)"
launch="$(cd "$(dirname "$0")/.." && pwd)"
root="${SANDBOX_ROOT:-../sandbox}"
branch="agent/${task}-${stamp}"; dir="${root}/${task}-${stamp}"
base="$(git rev-parse HEAD)"
git worktree add -q -b "$branch" "$dir" "$base"
cd "$dir"
if [ -n "${DRILL_SCHEMA:-}" ]; then   # drilled tasks: sources -> drill
  export OPSPULSE_RAW_SCHEMA="$DRILL_SCHEMA"  # in no file the agent edits
fi
mkdir -p .agent
# Harness setup, committed before the base so verify and the patch see
# only the agent's changes: live recipes (uncommitted task files), the bare
# arm's missing project files, and f04's planted model.
mkdir -p ch09_coding_agents/tasks
cp -a "$launch/ch09_coding_agents/tasks/." ch09_coding_agents/tasks/
if [ "${CH09_BARE:-}" = "1" ]; then
  rm -f AGENTS.md
  rm -rf .agents
fi
if [ "${CH09_SKILLS_INLINE:-}" = "1" ]; then  # same text, no Skills
  for f in .agents/skills/*/SKILL.md; do
    awk 'NR == 1 && /^---$/ { fm = 1; next }
         fm && /^---$/ { fm = 0; print d; next }
         fm && /^name:/ { sub(/^name: */, ""); print "## Skill: " $0 }
         fm && /^  / { sub(/^ +/, ""); d = d (d ? " " : "") $0 }
         fm { next }
         { print }' "$f" | { echo; cat; } >> AGENTS.md
    rm -f "$f"     # scripts stay: both arms run the same tools
  done
fi
if [ -n "${CH09_PLANT:-}" ]; then
  mkdir -p opspulse_dbt/models/intermediate
  cp "$launch/ch09_coding_agents/planted/${CH09_PLANT}.sql" \
     "$launch/ch09_coding_agents/planted/${CH09_PLANT}.yml" \
     opspulse_dbt/models/intermediate/
fi
git add -A -- . ':!.agent'
git -c user.email=harness@opspulse.example -c user.name=harness \
  commit -qm "harness: setup ${task}" >/dev/null || true  # no-op if none
base="$(git rev-parse HEAD)"
echo "$base" > .agent/base
goose run --recipe "ch09_coding_agents/tasks/${task}.yaml" \
  --max-turns 40 --output-format json > .agent/result.json || true
git add -A -- . ':!.agent' || true
git commit -qm "agent: ${task}" >/dev/null || true   # no-op if unchanged
if [ "$(git rev-parse HEAD)" != "$base" ]; then   # every commit since base
  git format-patch "$base" -o "../patches/${task}-${stamp}" >/dev/null
fi
echo "$dir"
