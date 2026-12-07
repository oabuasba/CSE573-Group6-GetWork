#!/usr/bin/env bash
# User-run judge calls for the human-eval pairs: the five judges label the pairs chosen by `human-eval select`.
# Only the pairs a model has not labeled yet cost a call (about 100 each for llama, kimi and mimo);
# gemma and granite are included so the run proves they need none (the submit step reports all pairs ok).
# Usage: bash scripts/bash/human_eval/judge_human_pairs.sh plan|submit|status|collect [NAME ...]
#        NAME is one of gemma llama granite kimi mimo (default: all five)
#        plan                       offline: seed the labels already paid for and count the new calls
#        USER_RUN_JUDGE=1 ENV_FILE=<secrets file> bash ... submit      upload the missing pairs as batch jobs
#        USER_RUN_JUDGE=1 ENV_FILE=<secrets file> bash ... status|collect
# Environment: JUDGE_RUN_DIR (default eval/human_eval_key/judge_run), ENV_FILE (optional), DRY_RUN=1 prints only.
# Agents never run submit, status or collect; the model table below equals judgesrc.DEFAULT_SOURCES.
source "$(dirname "${BASH_SOURCE[0]}")/../eval_plus/lib.sh"

# name model family
MODELS=(
  "gemma gemma4-31b-it google"
  "llama llama4-maverick-17b meta"
  "granite granite41-30b ibm"
  "kimi kimi-k3-1-pro moonshot"
  "mimo mimo-v2-6-pro xiaomi"
)
SEED_SOURCES=(eval/preliminary_results eval/plus/labels eval/plus/judges/granite41-30b
              eval/plus/judges/kimi-k3-1-pro eval/plus/judges/mimo-v2-6-pro)
JUDGE_RUN_DIR="${JUDGE_RUN_DIR:-eval/human_eval_key/judge_run}"
SLOT=judge-a
BATCH="$PY/batch_tasks.py"

usage() { echo "usage: $(basename "$0") plan|submit|status|collect [gemma|llama|granite|kimi|mimo ...]" >&2; exit 2; }

ACTION="${1:-}"
[[ "$ACTION" =~ ^(plan|submit|status|collect)$ ]] || usage
shift
SELECTED=()
for name in "$@"; do
  known=0
  for row in "${MODELS[@]}"; do [[ "${row%% *}" == "$name" ]] && known=1; done
  (( known )) || usage
  SELECTED+=("$name")
done
(( ${#SELECTED[@]} )) || for row in "${MODELS[@]}"; do SELECTED+=("${row%% *}"); done

if [[ "$ACTION" != plan && "${USER_RUN_JUDGE:-}" != "1" && "${DRY_RUN:-}" != "1" ]]; then
  echo "error: $(basename "$0") $ACTION makes real Voyager calls and is user-run only;" >&2
  echo "       set USER_RUN_JUDGE=1 yourself to run it (or DRY_RUN=1 to see the plan)" >&2
  exit 2
fi
[[ "$ACTION" == plan ]] || export USER_RUN_VOYAGER=1  # the gate of the existing Python scripts

ENV_ARGS=()
[[ -n "${ENV_FILE:-}" ]] && ENV_ARGS=(--env-file "$ENV_FILE")

model_of() { for row in "${MODELS[@]}"; do [[ "${row%% *}" == "$1" ]] && { read -r _ model family <<< "$row"; return; }; done; }

submit_model() {  # submit_model NAME EXTRA_ARGS...: seed the paid-for rows, then submit the missing pairs
  local name="$1"; shift
  local model family
  model_of "$name"
  local seed=(--dest "$JUDGE_RUN_DIR/$name" --slot "$SLOT=$model")
  local src
  for src in "${SEED_SOURCES[@]}"; do seed+=(--src "$src"); done
  step uv run python "$PY/seed_judge_rows.py" "${seed[@]}"
  step uv run python "$BATCH" submit-pairs --dir "$JUDGE_RUN_DIR/$name" --slot "$SLOT=$model:$family" \
    "$@" ${ENV_ARGS[@]+"${ENV_ARGS[@]}"}
}

case "$ACTION" in
  plan) for name in "${SELECTED[@]}"; do submit_model "$name" --dry-run; done ;;
  submit) for name in "${SELECTED[@]}"; do submit_model "$name"; done ;;
  status) step uv run python "$BATCH" status ${ENV_ARGS[@]+"${ENV_ARGS[@]}"} ;;
  collect)
    step uv run python "$BATCH" collect --wait ${ENV_ARGS[@]+"${ENV_ARGS[@]}"}
    note "run human-eval report after both authors finish" ;;
esac
