#!/usr/bin/env bash
# Shared helpers for scripts/bash/eval_plus/*.sh. Sourced, never run on its own.
# Every script that makes real Voyager calls refuses to start unless USER_RUN_VOYAGER=1 is set by you;
# DRY_RUN=1 prints what would run (and the call counts where a dry run exists) without any call.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."

BASE_EVAL="${BASE_EVAL:-eval/preliminary_results}"      # the baseline run folder (read only)
BASE_ART="${BASE_ART:-data/pipeline_run_v7}"            # the baseline artifacts (read only)
PROCESSED_DIR="${PROCESSED_DIR:-data/processed}"
PLUS_DIR="${PLUS_DIR:-eval/plus}"                      # every new eval output goes under here
VARIANTS_DIR="${VARIANTS_DIR:-artifacts_trial}"        # new artifact trees (git-ignored)
B2RECORD_ART="${B2RECORD_ART:-$VARIANTS_DIR/v7_b2record}"
WORKERS="${WORKERS:-4}"
EMBED=(--embed-backend voyager --embed-model qwen3-embedding-8b)
PY=scripts/python/eval_plus

step() { echo "==> $*"; if [[ "${DRY_RUN:-}" == "1" ]]; then return 0; fi; "$@"; }
# offline steps also run under DRY_RUN, so counts and checks are real
offline() { echo "==> $*"; "$@"; }
note() { echo "-- $*"; }

require_voyager() {
  if [[ "${DRY_RUN:-}" == "1" ]]; then
    note "DRY_RUN=1: printing the steps only, no Voyager calls"
    return 0
  fi
  if [[ "${USER_RUN_VOYAGER:-}" != "1" ]]; then
    echo "error: $(basename "$0") makes real Voyager calls and is user-run only;" >&2
    echo "       set USER_RUN_VOYAGER=1 yourself to run it (or DRY_RUN=1 to see the plan)" >&2
    exit 2
  fi
  export USER_RUN_JUDGE=1  # the gate of the existing evaluate scripts
}

require_fresh() {  # require_fresh DIR: refuse an existing, non-empty folder
  if [[ -d "$1" && -n "$(ls -A "$1" 2>/dev/null)" ]]; then
    echo "error: $1 already exists; pick a new folder (or delete it yourself if it is a failed attempt)" >&2
    exit 2
  fi
}

clone_into() {  # clone_into SRC DST: copy SRC's contents into DST (copy-on-write clone on APFS)
  mkdir -p "$2"
  cp -Rc "$1/." "$2/" 2>/dev/null || cp -R "$1/." "$2/"
}

seed_embed_cache() {  # seed_embed_cache FROM_ART TO_ART: reuse cached document embeddings
  local from="$1" to="$2" source
  for source in resumes postings; do
    if [[ -d "$from/documents/$source/_embed_cache" ]]; then
      step clone_into "$from/documents/$source/_embed_cache" "$to/documents/$source/_embed_cache"
    fi
  done
}

evaluate() { step uv run evaluate "$@"; }

# eval_variant ART EVAL_DIR: test-stage evaluation of an artifact tree on the baseline's test queries.
# Reuses every judge label already paid for (seeded from $BASE_EVAL and earlier eval/plus runs), so
# only pairs the variant newly retrieves are judged. Rubric: the baseline's frozen one.
eval_variant() {
  local art="$1" out="$2"
  local base=(--artifacts-dir "$art" --processed-dir "$PROCESSED_DIR" --out-dir "$out")
  local rubric_args=()
  if [[ -n "${RUBRIC_FILE:-}" ]]; then rubric_args=(--rubric-file "$RUBRIC_FILE"); fi
  require_fresh "$out"
  local sample_args=(--test-resumes "$(python3 -c "import json;print(len(json.load(open('$BASE_EVAL/sets.json'))['stages']['test']['resumes']))")"
                     --test-postings "$(python3 -c "import json;print(len(json.load(open('$BASE_EVAL/sets.json'))['stages']['test']['postings']))")")
  evaluate sample "${base[@]}" "${sample_args[@]}"
  [[ "${DRY_RUN:-}" == "1" ]] || step uv run python "$PY/same_queries.py" "$BASE_EVAL" "$out"
  evaluate freeze-rubric "${base[@]}" ${rubric_args[@]+"${rubric_args[@]}"}
  evaluate pool "${base[@]}" --stage test
  local srcs=(--src "$BASE_EVAL")
  local d
  for d in "$PLUS_DIR"/runs/*/; do [[ -d "$d/judges" && "${d%/}" != "$out" ]] && srcs+=(--src "${d%/}"); done
  step uv run python "$PY/seed_judge_rows.py" --dest "$out" "${srcs[@]}"
  evaluate judge "${base[@]}" --stage test --dry-run ${rubric_args[@]+"${rubric_args[@]}"}
  evaluate judge "${base[@]}" --stage test --workers "$WORKERS" ${rubric_args[@]+"${rubric_args[@]}"}
  evaluate agreement "${base[@]}" --scope judges --stage test ${rubric_args[@]+"${rubric_args[@]}"}
  evaluate metrics "${base[@]}" --labels judge --queries test
  evaluate ari "${base[@]}"
  evaluate report "${base[@]}" || note "report skipped (needs the full stage set); metrics.json is written"
}
