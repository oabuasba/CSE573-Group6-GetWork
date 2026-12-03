#!/usr/bin/env bash
# More Voyager batch work that can run while the experiment batches run (batch_tasks.py explains each kind).
#   embed            prepare the b2record and serialization trees offline, then batch-embed their texts
#                    (~5 trees; B2-record texts are shared, so ~96k texts in ~3,000 requests)
#   probes [N]       judge probes: order swap, repeat, unrelated pairs, skills deleted (N per mode, default 100)
#   rubric [FILE]    both judges on all test pairs under another rubric (default judge_v3.md; ~2,572 requests)
#   repeat [N]       both judges again on the first N test pairs (default 300): test-retest noise floor
#   rubric-probes [FILE] the skill-deletion probe (with its full-resume control) and unrelated pairs under another
#                    rubric (default judge_v4.md): does the rubric make the judges read skills? ~600 requests
#   probes-model MODEL   the deletion probe (with control) and unrelated pairs for another judge model (~300 requests)
#   third MODEL FAMILY   (REASONING=none|low|...|omit sets reasoning_effort; default: the judges' rule;
#                    MAX_TOKENS raises the 512-token reply budget for models that always reason)
#   third MODEL FAMILY   a third judge family on all test pairs (1,286 requests); pick MODEL with list_models.sh
#   all              embed + probes + rubric (what fits in Voyager's 10 running batches next to the experiments)
#   status | collect | cancel   every open submission of these kinds; collect also runs the follow-up steps
# Usage: USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_more.sh all
#        DRY_RUN=1 bash scripts/bash/eval_plus/batch_more.sh all        (request files and counts, no upload)
# Each submit refuses when it would exceed 10 open batches (Voyager's per-key limit); collect some first.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ACTION="${1:?usage: batch_more.sh embed|probes|rubric|rubric-probes|probes-model|repeat|third|all|status|collect|cancel}"; shift || true
T=(uv run python "$PY/batch_tasks.py")
COMMON=(--root "$PLUS_DIR/batches")
[[ -n "${ENV_FILE:-}" ]] && COMMON+=(--env-file "$ENV_FILE")
[[ "${DRY_RUN:-}" == "1" ]] && COMMON+=(--dry-run)
[[ -n "${WINDOW:-}" ]] && COMMON+=(--window "$WINDOW")
run() { if [[ "${DRY_RUN:-}" == "1" ]]; then offline "$@"; else step "$@"; fi; }
gate() { [[ "${DRY_RUN:-}" == "1" ]] || require_voyager; }

do_embed() {
  offline bash scripts/bash/eval_plus/prepare_trees.sh
  local trees=(); for t in "$VARIANTS_DIR"/v7_*; do [[ -f "$t/documents/resumes/resumes_documents.jsonl" && -f "$t/documents/postings/postings_documents.jsonl" && ! -d "$t/retrieval" ]] && trees+=("$t"); done
  (( ${#trees[@]} )) || { note "no prepared trees need embeddings"; return 0; }
  gate; run "${T[@]}" submit-embed "${trees[@]}" "${COMMON[@]}"
}
do_probes() { gate; run "${T[@]}" submit-probes --n "${1:-100}" --probe-dir "$PLUS_DIR/probes/judge" "${COMMON[@]}"; }
do_rubric_probes() {
  local rubric="${1:-src/getwork/evaluation/prompts/judge_v4.md}" stem
  stem="$(basename "${rubric%.*}")"
  gate; run "${T[@]}" submit-probes --rubric-file "$rubric" --mode ablate,ablate_base,negative --n "${N:-100}" \
    --probe-dir "$PLUS_DIR/probes/judge_$stem" "${COMMON[@]}"
}
do_probes_model() {  # the deletion probe (with control) and unrelated pairs for another judge model
  local model="${1:?probes-model needs MODEL}"
  gate; run "${T[@]}" submit-probes --models "$model" --mode ablate,ablate_base,negative --n "${N:-100}" \
    --reasoning-effort "${REASONING:-auto}" --max-tokens "${MAX_TOKENS:-512}" \
    --probe-dir "$PLUS_DIR/probes/model_$model" "${COMMON[@]}"
}
do_rubric() {
  local rubric="${1:-src/getwork/evaluation/prompts/judge_v3.md}" stem out
  stem="$(basename "${rubric%.*}")"; out="$PLUS_DIR/rubrics/$stem"
  if [[ ! -f "$out/rubric_frozen.json" ]]; then
    offline uv run python "$PY/clone_eval_dir.py" --src "$BASE_EVAL" --dest "$out" --drop-rubric
    offline uv run evaluate freeze-rubric --artifacts-dir "$BASE_ART" --processed-dir "$PROCESSED_DIR" --out-dir "$out" --rubric-file "$rubric"
    local srcs=(--src "$BASE_EVAL"); for d in eval/other/v7*/; do [[ -d "$d/judges" ]] && srcs+=(--src "${d%/}"); done
    offline uv run python "$PY/seed_judge_rows.py" --dest "$out" "${srcs[@]}"
  fi
  gate; run "${T[@]}" submit-pairs --dir "$out" --rubric-file "$rubric" "${COMMON[@]}"
}
do_repeat() {
  local n="${1:-300}" out="$PLUS_DIR/judges/repeat-${1:-300}"
  [[ -f "$out/pairs_test.parquet" ]] || offline uv run python "$PY/clone_eval_dir.py" --src "$BASE_EVAL" --dest "$out"
  gate; run "${T[@]}" submit-pairs --dir "$out" --limit "$n" "${COMMON[@]}"
}
do_third() {
  local model="${1:?third needs MODEL FAMILY}" family="${2:?third needs MODEL FAMILY}" out="$PLUS_DIR/judges/${1}"
  if [[ ! -f "$out/pairs_test.parquet" ]]; then
    offline uv run python "$PY/clone_eval_dir.py" --src "$BASE_EVAL" --dest "$out"
    offline uv run python "$PY/seed_judge_rows.py" --dest "$out" --src "$BASE_EVAL" --slot judge-b=llama4-maverick-17b
  fi
  gate; run "${T[@]}" submit-pairs --dir "$out" --slot "judge-a=$model:$family" \
    --reasoning-effort "${REASONING:-auto}" --max-tokens "${MAX_TOKENS:-512}" "${COMMON[@]}"
}
after_collect() {  # offline follow-ups, plus direct retries of anything the batches did not label
  for d in "$PLUS_DIR"/rubrics/*/; do
    [[ -f "$d/rubric_frozen.json" ]] || continue
    local stem; stem="$(basename "$d")"
    local rf="src/getwork/evaluation/prompts/$stem.md"; [[ -f "$rf" ]] || continue
    if uv run evaluate labels --artifacts-dir "$BASE_ART" --processed-dir "$PROCESSED_DIR" --out-dir "${d%/}" --rubric-file "$rf"; then
      uv run evaluate metrics --artifacts-dir "$BASE_ART" --processed-dir "$PROCESSED_DIR" --out-dir "${d%/}" --labels judge --queries test \
        || note "metrics for $d need every pair labeled; rerun after retries (rubric_sensitivity.sh judges leftovers directly)"
    fi
  done
  if [[ -d "$PLUS_DIR/probes/judge" ]]; then  # finds the batch rows done, retries failures directly, writes summary.json
    USER_RUN_VOYAGER=1 uv run python "$PY/judge_probes.py" --out-dir "$PLUS_DIR/probes/judge" ${ENV_FILE:+--env-file "$ENV_FILE"} || true
  fi
  for d in "$PLUS_DIR"/probes/judge_*/; do  # probes under other rubrics (rubric-probes)
    [[ -d "$d" ]] || continue
    local stem rf; stem="$(basename "$d")"; stem="${stem#judge_}"; rf="src/getwork/evaluation/prompts/$stem.md"
    [[ -f "$rf" ]] || continue
    USER_RUN_VOYAGER=1 uv run python "$PY/judge_probes.py" --out-dir "${d%/}" --rubric-file "$rf" \
      --mode ablate,ablate_base,negative --n "${N:-100}" ${ENV_FILE:+--env-file "$ENV_FILE"} || true
  done
  for d in "$PLUS_DIR"/probes/model_*/; do  # probes of other judge models (probes-model): summary only
    [[ -d "$d" ]] || continue
    local m; m="$(basename "$d")"; m="${m#model_}"
    USER_RUN_VOYAGER=1 uv run python "$PY/judge_probes.py" --out-dir "${d%/}" --models "$m" \
      --mode ablate,ablate_base,negative --n "${N:-100}" ${ENV_FILE:+--env-file "$ENV_FILE"} || true
  done
  bash scripts/bash/eval_plus/reports.sh
  note "embedding trees: run finish_trees.sh to finish them (doc-embed embed reads the filled cache, then retrieve run)"
}
case "$ACTION" in
  embed) do_embed ;;
  probes) do_probes "$@" ;;
  rubric-probes) do_rubric_probes "$@" ;;
  probes-model) do_probes_model "$@" ;;
  rubric) do_rubric "$@" ;;
  repeat) do_repeat "$@" ;;
  third) do_third "$@" ;;
  all) do_embed; do_probes; do_rubric ;;
  status) require_voyager; step "${T[@]}" status "${COMMON[@]}" ;;
  collect) require_voyager; step "${T[@]}" collect --wait --poll "${POLL:-60}" "${COMMON[@]}"; after_collect ;;
  cancel) require_voyager; step "${T[@]}" cancel "${COMMON[@]}" ;;
  *) echo "error: unknown action $ACTION" >&2; exit 2 ;;
esac
