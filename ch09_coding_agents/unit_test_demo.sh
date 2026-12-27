#!/usr/bin/env bash
# ch09_coding_agents/unit_test_demo.sh: Listing 9-10 on the f04 plant,
# then on the cast fix, in a scratch worktree (writes *_agent only).
set -uo pipefail
CODE="$(cd "$(dirname "$0")/.." && pwd)"
WT="$(mktemp -d /tmp/ch09-unit-XXXX)"
git -C "$CODE" worktree add -q --detach "$WT" HEAD
cd "$WT/opspulse_dbt"
mkdir -p models/intermediate
cp "$CODE"/ch09_coding_agents/planted/int_telemetry_null_share.* \
   "$CODE"/ch09_coding_agents/unit_tests/*.yml models/intermediate/
build() {
  "$CODE/.venv-dbt/bin/dbt" --no-use-colors build \
    --select int_telemetry_null_share --target agent \
    --vars '{schema_suffix: _agent}' --profiles-dir . 2>&1 \
    | grep -E "differs|^[-+]{3},|null_share_is_a_fraction .*(PASS|FAIL|ERROR)|Done\. " ; return 0
}
echo "== planted: count / count"
build
sed -i '' 's|^select count(\*) filter (where event_timestamp is null) / count(\*)|select cast(count(*) filter (where event_timestamp is null) as double)\n       / count(*)|' \
  models/intermediate/int_telemetry_null_share.sql
echo "== fixed:"; sed -n 2,3p models/intermediate/int_telemetry_null_share.sql
build
cd "$CODE" && git worktree remove --force "$WT"
