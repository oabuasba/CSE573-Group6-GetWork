#!/usr/bin/env bash
# Build a run with another cluster configuration ("clusters: vary k"), reusing the skill counts and
# skill embeddings of an existing tree, so no skill is embedded again.
# Default grid ids: kmeans-01 k=10 (v7), kmeans-02 k=15, kmeans-03 k=20, kmeans-04 k=30, kmeans-05 k=40,
# kmeans-06 k=60 (silhouette rises from 0.08 at k=10 to 0.13 at k=60); hdbscan-* and dbscan-* also work.
# Steps: copy alias, canonical and skills from SOURCE_ART -> taxonomy grid (offline) -> select CONFIG_ID ->
# name (LLM) -> build -> plot -> relabel (lookup only, offline) -> doc-embed build (B2 record order) ->
# doc-embed embed (Full only; B2 comes from the b2record cache) -> retrieve run.
# PREPARE_ONLY=1 stops before the document embeddings, for batch_more.sh embed.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_k.sh CONFIG_ID
#        e.g. build_k.sh kmeans-04                       -> artifacts_trial/v7_k_kmeans-04 (top 1000 skills)
#             SOURCE_ART=artifacts_trial/v7_top3000_kmeans-01 build_k.sh kmeans-04   (k sweep on top-3000 skills)
# ALLOW_MEMBER_NAMES=1 passes --allow-member-names to taxonomy build (see build_topn.sh for when that is right).
# Optional: DEST, SOURCE_ART (default data/pipeline_run_v7), NAME_METHOD (llm|heuristic), NAME_WORKERS,
#           NAME_OVERLAP_ROUNDS, NAME_FIT_ROUNDS (same meaning as in run_pipeline.sh).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
CONFIG_ID="${1:?usage: build_k.sh CONFIG_ID}"
SOURCE_ART="${SOURCE_ART:-$BASE_ART}"
if [[ "$SOURCE_ART" == "$BASE_ART" ]]; then
  DEST="${DEST:-$VARIANTS_DIR/v7_k_${CONFIG_ID}}"
else
  DEST="${DEST:-${SOURCE_ART%_kmeans-*}_${CONFIG_ID}}"
fi
NAME_METHOD="${NAME_METHOD:-llm}"
BUILD_ARGS=()
if [[ "$NAME_METHOD" == "heuristic" || "${ALLOW_MEMBER_NAMES:-}" == "1" ]]; then BUILD_ARGS=(--allow-member-names); fi
require_voyager
require_fresh "$DEST"
[[ "$DEST" != "$SOURCE_ART" ]] || { echo "error: DEST equals SOURCE_ART" >&2; exit 2; }
ART=(--artifacts-dir "$DEST")
for part in alias canonical skills; do
  step clone_into "$SOURCE_ART/$part" "$DEST/$part"
done
if [[ -d "$B2RECORD_ART" ]]; then
  seed_embed_cache "$B2RECORD_ART" "$DEST"
else
  note "no $B2RECORD_ART yet: B2 is embedded from scratch (run build_b2record.sh first to save that)"
fi
step uv run taxonomy grid "${ART[@]}"
step uv run taxonomy select "${ART[@]}" --config-id "$CONFIG_ID"
step uv run taxonomy name "${ART[@]}" --method "$NAME_METHOD" --workers "${NAME_WORKERS:-4}" \
  --overlap-rounds "${NAME_OVERLAP_ROUNDS:-2}" --fit-rounds "${NAME_FIT_ROUNDS:-1}" --force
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
note "built $DEST (config=$CONFIG_ID from the skills of $SOURCE_ART, b2_order=record)"
