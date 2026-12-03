#!/usr/bin/env bash
# Judge the same test pairs again with the same models and rubric (test-retest stability).
# At temperature 0 a judge should repeat itself; how often it does not is the noise floor of every
# kappa in the project (a judge cannot agree with another judge better than with itself).
# Cost: LIMIT pairs x 2 judges (default 300 pairs, 600 calls).
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/repeat_judge.sh [LIMIT]
# Output: eval/plus/judges/repeat-<LIMIT>/ and the panel report (the repeat raters appear as
#         gemma4-31b-it@repeat-300 and llama4-maverick-17b@repeat-300; their kappa with the original
#         rows is the test-retest kappa).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
LIMIT="${1:-300}"
OUT="${OUT:-$PLUS_DIR/judges/repeat-$LIMIT}"
require_voyager
require_fresh "$OUT"
BASE=(--artifacts-dir "$BASE_ART" --processed-dir "$PROCESSED_DIR" --out-dir "$OUT")
step uv run python "$PY/clone_eval_dir.py" --src "$BASE_EVAL" --dest "$OUT"
evaluate judge "${BASE[@]}" --stage test --limit "$LIMIT" --dry-run
evaluate judge "${BASE[@]}" --stage test --limit "$LIMIT" --workers "$WORKERS"
step bash scripts/bash/eval_plus/reports.sh   # rebuilds reports/judge_panel.md with every judge folder
