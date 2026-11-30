#!/usr/bin/env bash
# Run experiment jobs through the Voyager Batch API instead of hours of direct calls.
#   submit [JOB.json ...]   upload the unlabeled pairs of the jobs as batch jobs and return
#                           (default: every job in scripts/python/eval_plus/jobs/ except confirm_*.json)
#   status                  progress of the latest submission
#   collect                 wait for the batches, store the labels, retry leftovers directly, write leaderboards
#   cancel                  cancel the latest submission's unfinished batches
# Usage: DRY_RUN=1 bash scripts/bash/eval_plus/batch_jobs.sh submit            (request files only, no upload)
#        USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/batch_jobs.sh submit
#        USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/batch_jobs.sh collect   (safe to stop and rerun)
# Credentials: from the environment, or set ENV_FILE=.env to let the scripts read your .env.
# Optional: WINDOW (completion window, default 24h; 1h to 7d), POLL seconds (default 60), NAME (submission name).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ACTION="${1:?usage: batch_jobs.sh submit|status|collect|cancel [JOB.json ...]}"; shift
SELECT_FILE="$PLUS_DIR/select/sets.json"
COMMON=(--root "$PLUS_DIR/batches" --label-store "$PLUS_DIR/labels" --select-file "$SELECT_FILE"
        --out-root "$PLUS_DIR/experiments")
[[ -n "${ENV_FILE:-}" ]] && COMMON+=(--env-file "$ENV_FILE")
[[ -n "${NAME:-}" ]] && COMMON+=(--name "$NAME")
case "$ACTION" in
  submit)
    if (( $# )); then JOBS=("$@"); else JOBS=(); for j in "$PY"/jobs/*.json; do [[ "$(basename "$j")" == confirm_* ]] || JOBS+=("$j"); done; fi
    [[ -f "$SELECT_FILE" ]] || offline uv run python "$PY/make_select_set.py" --resumes "${SELECT_RESUMES:-50}" \
      --postings "${SELECT_POSTINGS:-50}" --out "$SELECT_FILE"
    RUNNABLE=()
    for j in "${JOBS[@]}"; do  # a job whose reference tree is not built yet is left out
      if uv run python "$PY/experiment.py" "$j" --select-file "$SELECT_FILE" --label-store "$PLUS_DIR/labels" --dry-run >/dev/null 2>&1; then
        RUNNABLE+=("$j"); else note "skipping $j (not runnable yet: a tree it needs is not built)"; fi
    done
    (( ${#RUNNABLE[@]} )) || { echo "error: no runnable job" >&2; exit 2; }
    if [[ "${DRY_RUN:-}" == "1" ]]; then
      offline uv run python "$PY/batch_judge.py" submit "${RUNNABLE[@]}" "${COMMON[@]}" --dry-run
    else
      require_voyager
      step uv run python "$PY/batch_judge.py" submit "${RUNNABLE[@]}" "${COMMON[@]}" --window "${WINDOW:-24h}"
    fi ;;
  status) require_voyager; step uv run python "$PY/batch_judge.py" status "${COMMON[@]}" ;;
  collect) require_voyager; step uv run python "$PY/batch_judge.py" collect "${COMMON[@]}" --wait --finish \
             --poll "${POLL:-60}" --workers "$WORKERS" ;;
  cancel) require_voyager; step uv run python "$PY/batch_judge.py" cancel "${COMMON[@]}" ;;
  *) echo "error: unknown action $ACTION" >&2; exit 2 ;;
esac
