#!/usr/bin/env bash
# Runs every pipeline step between structuring and the web client.
# Usage: [STRUCTURED_DIR=...] [ARTIFACTS_DIR=...] [PROCESSED_DIR=...] bash scripts/bash/run_pipeline.sh [CONFIG_ID]
#   STRUCTURED_DIR  structurer output, read by alias-table only (default data/structured)
#   ARTIFACTS_DIR   output tree for every later step (default artifacts)
#   PROCESSED_DIR   preprocessed parquet, read by relabel and doc-embed build (default data/processed)
# `taxonomy select` always runs right after grid, so the cluster count is fixed: the configuration is CONFIG_ID
#   (first argument), else $CLUSTER_CONFIG_ID, else kmeans-01 (k=10, exactly 10 clusters, no noise). Grid's own pick is overridden.
#   CLUSTER_CONFIG_ID  configuration id for `taxonomy select` when no argument is given (default kmeans-01).
#                   In the default grid: kmeans-01 k=10, kmeans-02 k=15, kmeans-03 k=20, kmeans-04 k=30, kmeans-05 k=40, kmeans-06 k=60.
#   TOP_N           optional positive integer: how many top skills `taxonomy counts` keeps (passed as --top-n);
#                   unset = the command's own default (1000). Use a fresh ARTIFACTS_DIR when you change it, for example
#                   ARTIFACTS_DIR=artifacts_trial/v8 TOP_N=3000 bash scripts/bash/run_pipeline.sh kmeans-04
#   B2_ORDER        optional: record (default, the final design) or grouped; passed to `doc-embed build --b2-order`.
#                   record keeps each record's own skill order in B2, so B2 no longer depends on the taxonomy.
#                   grouped reproduces v7 (B2 in the cluster order of Full).
#   FULL_FORMAT     optional: summary (default, the final design) or headers; passed to `doc-embed build --full-format`.
#                   summary = the skills in record order plus one "Skill areas: A (n), B (m)" line; headers = the v7 Full text
#                   with cluster headers (serialization_version ser_v1).
#   STOP_AFTER_DOCS optional: 1 stops after `doc-embed build` (no document embeddings, no retrieval), so the
#                   embeddings can be made another way (eval_plus batch_more.sh embed fills the same cache).
#   NAME_METHOD     how `taxonomy name` writes cluster names: llm (default, real LLM calls) or heuristic
#                   (offline runs only; member-list names then need --allow-member-names at build)
#   NAME_OVERLAP_ROUNDS  overlap review rounds after naming (default 2; 0 disables it; each round can make real LLM calls when NAME_METHOD is llm)
#   NAME_FIT_ROUNDS  fit review rounds after naming, before the overlap review (default 1; 0 disables it; it makes real LLM calls when NAME_METHOD is llm)
#   NAME_WORKERS    concurrent naming calls for `taxonomy name` (default 4; real LLM calls when NAME_METHOD is llm)
# `taxonomy plot` (after build) writes the cluster pictures to $ARTIFACTS_DIR/taxonomy/plots/ (offline, no model calls).
# The embed steps make real Voyager calls. `name --force` overwrites cluster_names.csv, and grid/select
# overwrite selection.json, so existing copies are first archived to $ARTIFACTS_DIR/taxonomy/archive/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

STRUCTURED_DIR="${STRUCTURED_DIR:-data/structured}"
ARTIFACTS_DIR="${ARTIFACTS_DIR:-artifacts}"
PROCESSED_DIR="${PROCESSED_DIR:-data/processed}"
NAME_METHOD="${NAME_METHOD:-llm}"
NAME_WORKERS="${NAME_WORKERS:-4}"
NAME_OVERLAP_ROUNDS="${NAME_OVERLAP_ROUNDS:-2}"
NAME_FIT_ROUNDS="${NAME_FIT_ROUNDS:-1}"
CLUSTER_CONFIG_ID="${1:-${CLUSTER_CONFIG_ID:-kmeans-01}}"
TAXONOMY_DIR="$ARTIFACTS_DIR/taxonomy"
TOP_N="${TOP_N:-}"
if [[ -n "$TOP_N" && ! "$TOP_N" =~ ^[1-9][0-9]*$ ]]; then
  echo "error: TOP_N must be a positive integer, got '$TOP_N'" >&2
  exit 2
fi
B2_ORDER="${B2_ORDER:-record}"
if [[ "$B2_ORDER" != "grouped" && "$B2_ORDER" != "record" ]]; then
  echo "error: B2_ORDER must be grouped or record, got '$B2_ORDER'" >&2
  exit 2
fi
FULL_FORMAT="${FULL_FORMAT:-summary}"
if [[ "$FULL_FORMAT" != "headers" && "$FULL_FORMAT" != "summary" ]]; then
  echo "error: FULL_FORMAT must be headers or summary, got '$FULL_FORMAT'" >&2
  exit 2
fi
COUNTS_ARGS=()
if [[ -n "$TOP_N" ]]; then
  COUNTS_ARGS=(--top-n "$TOP_N")
fi
echo "run_pipeline: ARTIFACTS_DIR=$ARTIFACTS_DIR TOP_N=${TOP_N:-default} CLUSTER_CONFIG_ID=$CLUSTER_CONFIG_ID B2_ORDER=$B2_ORDER FULL_FORMAT=$FULL_FORMAT"

step() { echo "==> $*"; "$@"; }

archive() {  # archive FILE: copy FILE to taxonomy/archive/<stem>_<UTC timestamp>.<ext>; quiet if absent
  local file="$1"
  [[ -f "$file" ]] || return 0
  local name
  name="$(basename "$file")"
  mkdir -p "$TAXONOMY_DIR/archive"
  cp "$file" "$TAXONOMY_DIR/archive/${name%.*}_$(date -u +%Y%m%dT%H%M%S%NZ).${name##*.}"
}

EMBED=(--embed-backend voyager --embed-model qwen3-embedding-8b)
ART=(--artifacts-dir "$ARTIFACTS_DIR")
BUILD_ARGS=()
if [[ "$NAME_METHOD" == "heuristic" ]]; then
  BUILD_ARGS=(--allow-member-names)
fi

step uv run alias-table build --structured-dir "$STRUCTURED_DIR" "${ART[@]}"
step uv run alias-table apply --structured-dir "$STRUCTURED_DIR" "${ART[@]}"
step uv run taxonomy counts "${ART[@]}" ${COUNTS_ARGS[@]+"${COUNTS_ARGS[@]}"}
step uv run taxonomy embed "${ART[@]}" "${EMBED[@]}"
archive "$TAXONOMY_DIR/selection.json"
step uv run taxonomy grid "${ART[@]}"
step uv run taxonomy select "${ART[@]}" --config-id "$CLUSTER_CONFIG_ID"
archive "$TAXONOMY_DIR/cluster_names.csv"
step uv run taxonomy name "${ART[@]}" --method "$NAME_METHOD" --workers "$NAME_WORKERS" --overlap-rounds "$NAME_OVERLAP_ROUNDS" --fit-rounds "$NAME_FIT_ROUNDS" --force
step uv run taxonomy build "${ART[@]}" ${BUILD_ARGS[@]+"${BUILD_ARGS[@]}"}
step uv run taxonomy plot "${ART[@]}"
step uv run relabel "${ART[@]}" --processed-dir "$PROCESSED_DIR"
step uv run doc-embed build "${ART[@]}" --processed-dir "$PROCESSED_DIR" --b2-order "$B2_ORDER" --full-format "$FULL_FORMAT"
if [[ "${STOP_AFTER_DOCS:-}" == "1" ]]; then
  echo "run_pipeline: STOP_AFTER_DOCS=1, stopping before doc-embed embed"
  exit 0
fi
step uv run doc-embed embed "${ART[@]}" "${EMBED[@]}"
step uv run retrieve run "${ART[@]}"
