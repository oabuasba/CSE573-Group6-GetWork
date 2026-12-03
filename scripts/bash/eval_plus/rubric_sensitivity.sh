#!/usr/bin/env bash
# Re-judge the baseline's test pairs under another rubric ("judge prompts: compare rubric versions").
# Rubric comparisons so far used 100 dev pairs and judge_v3 looked better on the 100 it was edited on
# (kappa 0.48 -> 0.57) but worse on 100 held-out pairs (0.46 -> 0.35). This runs a rubric on all test
# pairs and answers the question that matters: does the ranking of the systems change with the rubric?
# Cost: test pairs x 2 judges (2572 calls for the baseline's 1286 pairs), minus any rows already paid
# under that rubric (seeded from the v7 folders: the baseline, eval/other/v7*, earlier rubric runs).
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/rubric_sensitivity.sh RUBRIC_FILE
#        e.g. rubric_sensitivity.sh src/getwork/evaluation/prompts/judge_v3.md
# Output: eval/plus/rubrics/<rubric stem>/ (labels, metrics, agreement) and eval/plus/reports/rubric_<stem>.md
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
RUBRIC="${1:?usage: rubric_sensitivity.sh RUBRIC_FILE}"
[[ -f "$RUBRIC" ]] || { echo "error: rubric not found: $RUBRIC" >&2; exit 2; }
STEM="$(basename "${RUBRIC%.*}")"
OUT="${OUT:-$PLUS_DIR/rubrics/$STEM}"
require_voyager
require_fresh "$OUT"
BASE=(--artifacts-dir "$BASE_ART" --processed-dir "$PROCESSED_DIR" --out-dir "$OUT")
step uv run python "$PY/clone_eval_dir.py" --src "$BASE_EVAL" --dest "$OUT" --drop-rubric
evaluate freeze-rubric "${BASE[@]}" --rubric-file "$RUBRIC"
srcs=(--src "$BASE_EVAL"); for d in eval/other/v7*/ "$PLUS_DIR"/rubrics/*/; do [[ -d "$d/judges" && "${d%/}" != "$OUT" ]] && srcs+=(--src "${d%/}"); done
step uv run python "$PY/seed_judge_rows.py" --dest "$OUT" "${srcs[@]}"
evaluate judge "${BASE[@]}" --stage test --rubric-file "$RUBRIC" --dry-run
evaluate judge "${BASE[@]}" --stage test --rubric-file "$RUBRIC" --workers "$WORKERS"
evaluate agreement "${BASE[@]}" --scope judges --stage test --rubric-file "$RUBRIC"
evaluate metrics "${BASE[@]}" --labels judge --queries test
step bash scripts/bash/eval_plus/reports.sh   # writes reports/rubric_<stem>.md (panel under this rubric)
step uv run evaluate compare-rubrics --out-dir "$BASE_EVAL" --out-dir "$OUT" --format table
