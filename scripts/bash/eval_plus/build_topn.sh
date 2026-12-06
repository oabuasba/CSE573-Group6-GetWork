#!/usr/bin/env bash
# Build a full pipeline run that keeps the top TOP_N skills instead of 1000 ("skills retained").
# Why: with 1000 skills, 35% of resume and 46% of posting skill mentions fall into "Other", where the
# taxonomy gives no credit. More skills shrink "Other"; this tests whether that helps Full.
# B2 is built in record order (as in build_b2record.sh), so B2 stays the same across the sweep and only
# Full changes. Its embeddings are seeded from the b2record tree when it exists, so B2 costs nothing.
# Cost (Voyager): skill embeddings for TOP_N skills, LLM cluster naming (k names plus review rounds),
# and the Full texts of about 19k documents.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_topn.sh TOP_N [CONFIG_ID]
#        e.g. build_topn.sh 2000         -> artifacts_trial/v7_top2000_kmeans-01
#             build_topn.sh 3000 kmeans-04
# PREPARE_ONLY=1 stops before the document embeddings (skill embeddings and cluster naming still run, a few
#   hundred direct calls); then batch_more.sh embed + collect + finish_trees.sh do the rest through batches.
# If taxonomy build stops with "names for cluster ids [...] are lists of member skills", read those names in
#   taxonomy/cluster_names.csv: a real concept label (e.g. "Network Infrastructure" when "Infrastructure" is itself
#   a selected skill) is a false alarm; resume with RESUME=1 ALLOW_MEMBER_NAMES=1. Otherwise edit the name first.
# RESUME=1 continues a run that stopped after cluster naming (keeps the paid skill embeddings and names):
#   it runs taxonomy build, plot, relabel and doc-embed build, then embed + retrieve unless PREPARE_ONLY=1.
# Optional: DEST=<folder>, NAME_METHOD=heuristic (offline names), plus every run_pipeline.sh variable.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
TOP_N="${1:?usage: build_topn.sh TOP_N [CONFIG_ID]}"
CONFIG_ID="${2:-kmeans-01}"
DEST="${DEST:-$VARIANTS_DIR/v7_top${TOP_N}_${CONFIG_ID}}"
require_voyager
if [[ "${RESUME:-}" == "1" ]]; then
  [[ -f "$DEST/taxonomy/cluster_names.csv" ]] || { echo "error: $DEST has no cluster names; nothing to resume" >&2; exit 2; }
  ART=(--artifacts-dir "$DEST")
  BUILD_ARGS=()
  if [[ "${NAME_METHOD:-llm}" == "heuristic" || "${ALLOW_MEMBER_NAMES:-}" == "1" ]]; then BUILD_ARGS=(--allow-member-names); fi
  step uv run taxonomy build "${ART[@]}" ${BUILD_ARGS[@]+"${BUILD_ARGS[@]}"}
  step uv run taxonomy plot "${ART[@]}"
  step uv run relabel "${ART[@]}" --processed-dir "$PROCESSED_DIR"
  step uv run doc-embed build "${ART[@]}" --processed-dir "$PROCESSED_DIR" --b2-order record
  if [[ "${PREPARE_ONLY:-}" == "1" ]]; then
    note "PREPARE_ONLY=1: $DEST is ready for batch_more.sh embed (then collect, then finish_trees.sh)"
    exit 0
  fi
  step uv run doc-embed embed "${ART[@]}" "${EMBED[@]}"
  step uv run retrieve run "${ART[@]}"
  note "built $DEST (resumed)"
  exit 0
fi
require_fresh "$DEST"
if [[ -d "$B2RECORD_ART" ]]; then
  seed_embed_cache "$B2RECORD_ART" "$DEST"
else
  note "no $B2RECORD_ART yet: B2 is embedded from scratch (run build_b2record.sh first to save that)"
fi
step env ARTIFACTS_DIR="$DEST" TOP_N="$TOP_N" B2_ORDER=record FULL_FORMAT=headers STOP_AFTER_DOCS="${PREPARE_ONLY:-}" \
  bash scripts/bash/run_pipeline.sh "$CONFIG_ID"
note "built $DEST (top_n=$TOP_N, config=$CONFIG_ID, b2_order=record)"
