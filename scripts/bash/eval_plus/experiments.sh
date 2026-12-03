#!/usr/bin/env bash
# Batch runner: run experiment job files one after another, unattended. Each job ranks its systems on the
# selection queries, judges only pairs nobody has labeled yet, and writes eval/plus/experiments/<name>/leaderboard.md.
# First run makes the selection set (offline, once). Every job is dry-run first (prints its new pairs); a job
# whose new pairs exceed MAX_NEW_PAIRS is skipped. One failed job does not stop the batch; the summary at the
# end lists each job's result. Logs: eval/plus/experiments/<name>/log.txt.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/experiments.sh [JOB.json ...]
#        default: every job in scripts/python/eval_plus/jobs/ (except confirm_*.json, which use the test set)
#        DRY_RUN=1 bash scripts/bash/eval_plus/experiments.sh     (counts only, no calls)
# Optional: MAX_NEW_PAIRS (default 3000 per job), SELECT_RESUMES / SELECT_POSTINGS (default 50 each).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
JOBS_DIR="$PY/jobs"
if (( $# )); then JOBS=("$@"); else JOBS=(); for j in "$JOBS_DIR"/*.json; do [[ "$(basename "$j")" == confirm_* ]] || JOBS+=("$j"); done; fi
SELECT_FILE="$PLUS_DIR/select/sets.json"
[[ -f "$SELECT_FILE" ]] || offline uv run python "$PY/make_select_set.py" --resumes "${SELECT_RESUMES:-50}" \
  --postings "${SELECT_POSTINGS:-50}" --out "$SELECT_FILE"
require_voyager
declare -a SUMMARY=()
for job in "${JOBS[@]}"; do
  name="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['name'])" "$job")"
  log="$PLUS_DIR/experiments/$name/log.txt"; mkdir -p "$(dirname "$log")"
  echo "######## $name ($job)"
  if ! plan="$(uv run python "$PY/experiment.py" "$job" --select-file "$SELECT_FILE" --label-store "$PLUS_DIR/labels" --out-root "$PLUS_DIR/experiments" --dry-run 2>&1)"; then
    echo "$plan" > "$log"; echo "$plan" | tail -1
    SUMMARY+=("$name: SKIPPED, not runnable yet ($(echo "$plan" | tail -1))"); continue
  fi
  echo "$plan" > "$log"; plan="$(echo "$plan" | tail -1)"; echo "$plan"
  if [[ "${DRY_RUN:-}" == "1" ]]; then SUMMARY+=("$name: planned ($plan)"); continue; fi
  if uv run python "$PY/experiment.py" "$job" --select-file "$SELECT_FILE" --label-store "$PLUS_DIR/labels" --out-root "$PLUS_DIR/experiments" --workers "$WORKERS" \
       --max-new-pairs "${MAX_NEW_PAIRS:-3000}" >> "$log" 2>&1; then
    SUMMARY+=("$name: done -> $PLUS_DIR/experiments/$name/leaderboard.md")
  else
    SUMMARY+=("$name: FAILED (see $log)")
  fi
done
echo; echo "== batch summary"; printf '%s\n' "${SUMMARY[@]}"
