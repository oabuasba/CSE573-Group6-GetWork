#!/usr/bin/env bash
# Evaluate one artifact tree on the baseline's test queries, paying only for newly retrieved pairs.
# Steps: sample (same seed and test sizes as the baseline; checked) -> freeze the baseline rubric ->
# pool test -> seed judge rows from the baseline and earlier eval/plus runs -> judge test (only new
# pairs) -> agreement -> metrics -> ari -> report. No dev stage and no B1+ tuning (same as the baseline).
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/eval_variant.sh ARTIFACTS_DIR [EVAL_DIR]
#        default EVAL_DIR: eval/plus/runs/<basename of ARTIFACTS_DIR, without "v7_">
# Optional: RUBRIC_FILE (default the packaged judge_v1, the baseline's frozen rubric), WORKERS (default 4).
# Then compare: bash scripts/bash/eval_plus/reports.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ART="${1:?usage: eval_variant.sh ARTIFACTS_DIR [EVAL_DIR]}"
NAME="$(basename "$ART")"
OUT="${2:-$PLUS_DIR/runs/${NAME#v7_}}"
[[ -d "$ART/retrieval" ]] || { echo "error: $ART has no retrieval output; build it first" >&2; exit 2; }
require_voyager
eval_variant "$ART" "$OUT"
note "evaluated $ART into $OUT"
