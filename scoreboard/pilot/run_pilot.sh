#!/bin/sh
# Run (or resume) the Phase 0 pilot: main set, then business set, then
# summaries. Safe to re-run: finished runs are skipped.
#   nohup scoreboard/pilot/run_pilot.sh >/dev/null 2>&1 &
cd "$(dirname "$0")/../.." || exit 1
R=scoreboard/results
PY=".venv/bin/python -u scoreboard/pilot/pilot.py"
M="--models gemma4:12b gpt-oss:20b --runs 3"
$PY $M --out pilot_2026-12-13.jsonl 2>&1 | grep --line-buffered -v '^INFO' >> $R/pilot_2026-12-13.log
$PY $M --questions questions_business.yaml --out pilot_business_2026-12-13.jsonl \
  2>&1 | grep --line-buffered -v '^INFO' >> $R/pilot_business_2026-12-13.log
{ echo "== main"; $PY --summary --out pilot_2026-12-13.jsonl
  echo "== business"; $PY --summary --out pilot_business_2026-12-13.jsonl
} 2>&1 | grep -v '^INFO' > $R/pilot_summaries.txt
echo "done $(date)" >> $R/pilot_summaries.txt
