#!/usr/bin/env bash
# Build a tree whose Full text uses another format (scripts/python/eval_plus/reserialize.py lists them:
# headers, no_other, summary, areas_first, expand). Tests whether the taxonomy helps when written differently.
# Starts from the b2record tree (B2 in record order), so B2 is unchanged and comes from the embedding cache;
# only the ~19k Full texts are embedded.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_serialization.sh FORMAT [SOURCE_ART]
#        e.g. build_serialization.sh summary            -> artifacts_trial/v7_ser_summary
#             build_serialization.sh expand artifacts_trial/v7_top3000_kmeans-01   (on another variant)
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
FORMAT="${1:?usage: build_serialization.sh FORMAT [SOURCE_ART]}"
SOURCE_ART="${2:-$B2RECORD_ART}"
if [[ "$SOURCE_ART" == "$B2RECORD_ART" ]]; then DEST="${DEST:-$VARIANTS_DIR/v7_ser_$FORMAT}"; else DEST="${DEST:-${SOURCE_ART}_ser_$FORMAT}"; fi
require_voyager
[[ -d "$SOURCE_ART/documents" || "${DRY_RUN:-}" == "1" ]] || { echo "error: $SOURCE_ART not built (run build_b2record.sh first)" >&2; exit 2; }
require_fresh "$DEST"
ART=(--artifacts-dir "$DEST")
step clone_into "$SOURCE_ART" "$DEST"
step uv run python "$PY/reserialize.py" --tree "$DEST" --format "$FORMAT"
step uv run doc-embed embed "${ART[@]}" "${EMBED[@]}"
step uv run retrieve run "${ART[@]}"
note "built $DEST (Full format $FORMAT)"
