#!/usr/bin/env bash
# Judge probes without human labels: order swap, repeat, negative controls and skill ablation
# (scripts/python/eval_plus/judge_probes.py explains each). Both default judges, rubric judge_v1.
# Cost: N items x 4 modes x 2 judges (default N=100: 800 calls). MODE=swap|repeat|negative|ablate runs one.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/judge_probes.sh
#        MODE=negative N=200 USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/judge_probes.sh
# Output: eval/plus/probes/judge/<mode>/<model>.jsonl and summary.json (re-running resumes)
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ARGS=(--mode "${MODE:-all}" --n "${N:-100}" --base "$BASE_EVAL" --artifacts-dir "$BASE_ART"
      --processed-dir "$PROCESSED_DIR" --out-dir "${OUT:-$PLUS_DIR/probes/judge}" --workers "$WORKERS")
[[ -n "${RUBRIC_FILE:-}" ]] && ARGS+=(--rubric-file "$RUBRIC_FILE")
offline uv run python "$PY/judge_probes.py" "${ARGS[@]}" --dry-run
require_voyager
step env USER_RUN_VOYAGER=1 uv run python "$PY/judge_probes.py" "${ARGS[@]}"
