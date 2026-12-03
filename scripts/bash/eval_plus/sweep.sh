#!/usr/bin/env bash
# Build and evaluate a list of variants, skipping any tree or run folder that already exists, then
# write the comparison report. Each variant is one word:
#   b2record           v7 with B2 in record order (build_b2record.sh); always built first if listed
#   top:N              top N skills, k=10 (build_topn.sh N)
#   top:N:CONFIG       top N skills with a cluster config, e.g. top:3000:kmeans-04
#   k:CONFIG           v7 skills (top 1000) with another cluster config, e.g. k:kmeans-04 (build_k.sh)
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/sweep.sh
#        VARIANTS="b2record top:2000 k:kmeans-04" USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/sweep.sh
#        DRY_RUN=1 bash scripts/bash/eval_plus/sweep.sh     (prints the plan, no calls)
# Default VARIANTS: b2record top:2000 top:3000 k:kmeans-02 k:kmeans-04 k:kmeans-05
# A failed step stops the sweep; re-running continues with the variants not finished yet (delete a
# half-built tree or run folder yourself first, the build and eval steps refuse to reuse one).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
VARIANTS="${VARIANTS:-b2record top:2000 top:3000 k:kmeans-02 k:kmeans-04 k:kmeans-05}"
require_voyager
HERE="scripts/bash/eval_plus"
for v in $VARIANTS; do
  IFS=: read -r kind a b <<< "$v"
  case "$kind" in
    b2record) art="$B2RECORD_ART"; build=(bash "$HERE/build_b2record.sh" "$art") ;;
    top) cfg="${b:-kmeans-01}"; art="$VARIANTS_DIR/v7_top${a}_${cfg}"; build=(bash "$HERE/build_topn.sh" "$a" "$cfg") ;;
    k) art="$VARIANTS_DIR/v7_k_${a}"; build=(bash "$HERE/build_k.sh" "$a") ;;
    *) echo "error: unknown variant '$v' (use b2record, top:N[:CONFIG] or k:CONFIG)" >&2; exit 2 ;;
  esac
  name="$(basename "$art")"; out="$PLUS_DIR/runs/${name#v7_}"
  echo "######## $v -> $art -> $out"
  if [[ -d "$art/retrieval" ]]; then note "built already: $art"; else step "${build[@]}"; fi
  if [[ -f "$out/metrics.json" ]]; then note "evaluated already: $out"; else step bash "$HERE/eval_variant.sh" "$art" "$out"; fi
done
step bash "$HERE/reports.sh"
