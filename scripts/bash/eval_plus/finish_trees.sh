#!/usr/bin/env bash
# Finish prepared trees after their batch embeddings are collected: doc-embed embed (reads the filled
# cache; any chunk the batch missed is embedded directly) and retrieve run. One probe request per tree.
# Usage: USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/finish_trees.sh [TREE ...]
#        default: v7_b2record and every v7_ser_* tree under artifacts_trial/ that has no retrieval output yet
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
TREES=("$@")
if (( ! ${#TREES[@]} )); then
  for t in "$VARIANTS_DIR"/v7_*; do [[ -f "$t/documents/resumes/resumes_documents.jsonl" && -f "$t/documents/postings/postings_documents.jsonl" && ! -d "$t/retrieval" ]] && TREES+=("$t"); done
fi
(( ${#TREES[@]} )) || { note "no prepared trees waiting"; exit 0; }
require_voyager
ENV_ARGS=(); [[ -n "${ENV_FILE:-}" ]] && ENV_ARGS=(--env-file "$ENV_FILE")
for t in "${TREES[@]}"; do
  step uv run doc-embed embed --artifacts-dir "$t" "${EMBED[@]}" ${ENV_ARGS[@]+"${ENV_ARGS[@]}"}
  step uv run retrieve run --artifacts-dir "$t"
  note "finished $t"
done
