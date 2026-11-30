#!/usr/bin/env bash
# Build a tree where an LLM assigns the skills the taxonomy does not know to a cluster (relabel --use-llm)
# instead of putting them all in "Other" (35% of resume and 46% of posting skill mentions in v7).
# This attacks the same weakness as a larger top-N without changing the taxonomy itself.
# The LLM also re-reads incomplete documents and may add skills, which changes B2 for those documents
# too; MIN_KNOWN=0 (the default here) stops the low-coverage re-reads, so only documents with no or
# very few skills are re-read. Compare both B2 and Full of this tree in the experiment.
# Cost (your VOYAGER_MODEL): about n_unseen_distinct / 50 calls per source (53,535 unseen resume skills in v7,
# so ~1,100 calls) plus one call per re-read document, then ~19k Full embeddings. The relabel cache makes a
# stopped run resumable: rerun the same command.
# PREPARE_ONLY=1 stops before the document embeddings, for batch_more.sh embed.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_relabel_llm.sh [SOURCE_ART]
#        default SOURCE_ART artifacts_trial/v7_b2record -> artifacts_trial/v7_relabel_llm
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
SOURCE_ART="${1:-$B2RECORD_ART}"
if [[ "$SOURCE_ART" == "$B2RECORD_ART" ]]; then DEST="${DEST:-$VARIANTS_DIR/v7_relabel_llm}"; else DEST="${DEST:-${SOURCE_ART}_relabel_llm}"; fi
require_voyager
[[ -d "$SOURCE_ART/documents" || "${DRY_RUN:-}" == "1" ]] || { echo "error: $SOURCE_ART not built (run build_b2record.sh first)" >&2; exit 2; }
if [[ -d "$DEST/relabeled/_cache" && ! -d "$DEST/retrieval" ]]; then
  note "resuming the LLM relabel in $DEST"
else
  require_fresh "$DEST"
  step clone_into "$SOURCE_ART" "$DEST"
  step rm -rf "$DEST/retrieval"   # the source's rankings are stale here; a later step rebuilds them
fi
ART=(--artifacts-dir "$DEST")
for source in resumes postings; do
  step uv run relabel "${ART[@]}" --processed-dir "$PROCESSED_DIR" --source "$source" --use-llm --min-known "${MIN_KNOWN:-0}"
done
step uv run doc-embed build "${ART[@]}" --processed-dir "$PROCESSED_DIR" --b2-order record
if [[ "${PREPARE_ONLY:-}" == "1" ]]; then
  note "PREPARE_ONLY=1: $DEST is ready for batch_more.sh embed (then collect, then finish_trees.sh)"
  exit 0
fi
step uv run doc-embed embed "${ART[@]}" "${EMBED[@]}"
step uv run retrieve run "${ART[@]}"
note "built $DEST (relabel_mode=llm)"
