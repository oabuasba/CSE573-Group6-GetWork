#!/usr/bin/env bash
# Controlled substitution test (React -> Vue.js vs React -> Java, and five more pairs): how far the
# original top 10 moves in Full, B2 and B1+ when one skill is swapped for a related or an unrelated one.
# Run it on v7 and on any built variant (pass its tree) to see whether a variant's taxonomy separates
# near from far skills better. Cost: N_RESUMES x 6 substitutions x 3 texts x 2 systems embeddings
# (default 30: 1080 short texts), cached under the output folder.
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/substitution.sh [ARTIFACTS_DIR]
#        SUBS_FILE=my_subs.json N_RESUMES=50 ... (SUBS_FILE: JSON list of {"source","near","far"})
# Output: eval/plus/probes/substitution/<tree name>/summary.json and rows.jsonl
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ART="${1:-$BASE_ART}"
ARGS=(--artifacts-dir "$ART" --n-resumes "${N_RESUMES:-30}" --out-dir "${OUT:-$PLUS_DIR/probes/substitution/$(basename "$ART")}")
[[ -n "${SUBS_FILE:-}" ]] && ARGS+=(--subs-file "$SUBS_FILE")
offline uv run python "$PY/substitution.py" "${ARGS[@]}" --dry-run
require_voyager
step env USER_RUN_VOYAGER=1 uv run python "$PY/substitution.py" "${ARGS[@]}"
