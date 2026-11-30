#!/usr/bin/env bash
# Offline: prepare artifact trees whose only remaining step is embedding, so the embeddings can go
# through the Voyager Batch API (batch_tasks.py submit-embed) instead of direct calls.
#   v7_b2record        v7 with B2 in record order (doc-embed build --b2-order record)
#   v7_ser_<format>    v7_b2record with the Full text rewritten (reserialize.py), for each FORMAT
# No model calls. Trees that already exist are left alone. Top-N, k and LLM-relabel trees are not
# prepared here: they need LLM calls (cluster naming, relabeling) before their texts exist.
# Usage: bash scripts/bash/eval_plus/prepare_trees.sh [FORMAT ...]   (default: no_other summary areas_first expand)
# Then:  USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_more.sh embed
#        ... collect ..., then: USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/finish_trees.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
FORMATS=("$@"); (( ${#FORMATS[@]} )) || FORMATS=(no_other summary areas_first expand)
if [[ -d "$B2RECORD_ART/documents" ]]; then
  note "exists: $B2RECORD_ART"
else
  offline clone_into "$BASE_ART" "$B2RECORD_ART"
  offline rm -rf "$B2RECORD_ART/retrieval"   # stale v7 rankings; finish_trees.sh writes new ones
  offline uv run doc-embed build --artifacts-dir "$B2RECORD_ART" --processed-dir "$PROCESSED_DIR" --b2-order record > /dev/null
fi
# SOURCES: trees to rewrite (default the b2record tree). Any built tree works, e.g. the top-N and k trees:
#   SOURCES="artifacts_trial/v7_top2000_kmeans-01 artifacts_trial/v7_k_kmeans-04" bash prepare_trees.sh summary
# writes <source>_ser_<format> (v7_ser_<format> for the b2record tree).
for src in ${SOURCES:-$B2RECORD_ART}; do
  [[ -f "$src/documents/resumes/resumes_documents.jsonl" ]] || { echo "error: $src has no documents" >&2; exit 2; }
  for f in "${FORMATS[@]}"; do
    if [[ "$src" == "$B2RECORD_ART" ]]; then dest="$VARIANTS_DIR/v7_ser_$f"; else dest="${src}_ser_$f"; fi
    if [[ -d "$dest/documents" ]]; then note "exists: $dest"; continue; fi
    offline clone_into "$src" "$dest"
    offline rm -rf "$dest/retrieval"
    offline uv run python "$PY/reserialize.py" --tree "$dest" --format "$f" > /dev/null
    note "prepared $dest"
  done
done
