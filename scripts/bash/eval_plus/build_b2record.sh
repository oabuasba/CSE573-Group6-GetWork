#!/usr/bin/env bash
# Build the v7 artifacts again with B2 in record order (doc-embed build --b2-order record).
# Why: in v7 B2 keeps Full's cluster grouping, so B2 and Full embed the same skills in the same order and
# differ only by the cluster headers. With record order B2 no longer depends on the taxonomy, so it is a
# fixed baseline for the top-N and k sweeps. Build this first: the sweeps reuse its B2 embeddings.
# Cost: Full texts are unchanged and come from the copied embedding cache; only the B2 texts (about
# 19k documents) are embedded again with Voyager. Nothing else calls a model.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_b2record.sh [DEST]   (default artifacts_trial/v7_b2record)
#        then: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/eval_variant.sh artifacts_trial/v7_b2record
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
DEST="${1:-$B2RECORD_ART}"
require_voyager
require_fresh "$DEST"
ART=(--artifacts-dir "$DEST")
step clone_into "$BASE_ART" "$DEST"
step uv run doc-embed build "${ART[@]}" --processed-dir "$PROCESSED_DIR" --b2-order record
step uv run doc-embed embed "${ART[@]}" "${EMBED[@]}"
step uv run retrieve run "${ART[@]}"
note "built $DEST (b2_order=record)"
