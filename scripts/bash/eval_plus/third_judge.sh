#!/usr/bin/env bash
# Add another judge model on the baseline's test pairs ("judge models: try other models").
# The new model takes one judge slot (default judge-a, replacing gemma); the other slot keeps its
# already-paid rows, so the cost is one model over the test pairs (1286 pairs in the baseline).
# The result is a panel of three: the offline judge_panel report then gives three-way agreement
# (Fleiss kappa), a median-of-three label, and whether the system ranking holds under every judge.
# The model must come from a family other than both current judges (google, meta) and must not be
# the pipeline model qwen38-27b; list the candidates with list_models.sh.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/third_judge.sh MODEL FAMILY [SLOT]
#        e.g. third_judge.sh mistral-large mistral          (SLOT a: new model + llama)
#             third_judge.sh mistral-large mistral b        (SLOT b: gemma + new model)
# Output: eval/plus/judges/<MODEL>/ and eval/plus/reports/judge_panel.md
# Optional: LIMIT=N judges only the first N test pairs by pair id (a cheap first look; the panel then
#           reports agreement but skips the ranking table for that judge), REASONING (judge --reasoning-effort).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
MODEL="${1:?usage: third_judge.sh MODEL FAMILY [a|b]}"
FAMILY="${2:?usage: third_judge.sh MODEL FAMILY [a|b]}"
SLOT="${3:-a}"
case "$SLOT" in
  a) MODELS="$MODEL,llama4-maverick-17b"; FAMILIES="$FAMILY,meta"; KEEP=(--slot judge-b=llama4-maverick-17b) ;;
  b) MODELS="gemma4-31b-it,$MODEL"; FAMILIES="google,$FAMILY"; KEEP=(--slot judge-a=gemma4-31b-it) ;;
  *) echo "error: SLOT must be a or b" >&2; exit 2 ;;
esac
OUT="${OUT:-$PLUS_DIR/judges/$MODEL}"
require_voyager
require_fresh "$OUT"
BASE=(--artifacts-dir "$BASE_ART" --processed-dir "$PROCESSED_DIR" --out-dir "$OUT")
JUDGE=(--judge-models "$MODELS" --judge-families "$FAMILIES" --workers "$WORKERS")
[[ -n "${REASONING:-}" ]] && JUDGE+=(--reasoning-effort "$REASONING")
[[ -n "${LIMIT:-}" ]] && JUDGE+=(--limit "$LIMIT")
step uv run python "$PY/clone_eval_dir.py" --src "$BASE_EVAL" --dest "$OUT"
step uv run python "$PY/seed_judge_rows.py" --dest "$OUT" --src "$BASE_EVAL" "${KEEP[@]}"
evaluate judge "${BASE[@]}" "${JUDGE[@]}" --preflight
evaluate judge "${BASE[@]}" "${JUDGE[@]}" --stage test --dry-run
evaluate judge "${BASE[@]}" "${JUDGE[@]}" --stage test
evaluate agreement "${BASE[@]}" --scope judges --stage test
step bash scripts/bash/eval_plus/reports.sh   # rebuilds reports/judge_panel.md with every judge folder
