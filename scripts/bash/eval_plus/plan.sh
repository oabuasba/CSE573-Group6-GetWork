#!/usr/bin/env bash
# Offline: print what every eval_plus script would do and roughly how many calls it costs. No model calls.
# Usage: bash scripts/bash/eval_plus/plan.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
n_test=$(uv run python -c "import pyarrow.parquet as pq;print(pq.read_table('$BASE_EVAL/pairs_test.parquet').num_rows)")
echo "baseline: $BASE_EVAL ($n_test test pairs), artifacts $BASE_ART"
echo
echo "== judge calls (each call = one pair, one judge)"
echo "third_judge.sh MODEL FAMILY      $n_test calls (one new model on every test pair)"
echo "rubric_sensitivity.sh RUBRIC     up to $((2 * n_test)) calls (both judges, minus rows already paid)"
echo "repeat_judge.sh [300]            600 calls"
uv run python "$PY/judge_probes.py" --base "$BASE_EVAL" --artifacts-dir "$BASE_ART" --dry-run | sed 's/^/judge_probes.sh                  /'
uv run python "$PY/explanations.py" --base "$BASE_EVAL" --artifacts-dir "$BASE_ART" --dry-run | sed 's/^/explanations.sh                  /'
echo
echo "== embedding calls"
uv run python "$PY/substitution.py" --artifacts-dir "$BASE_ART" --dry-run | tail -1 | sed 's/^/substitution.sh                  /'
echo "build_b2record.sh                about 19k B2 texts (Full comes from the cache)"
echo "build_topn.sh N [CONFIG]         N skill texts + about 19k Full texts + LLM cluster naming (B2 from the b2record cache)"
echo "build_k.sh CONFIG                about 19k Full texts + LLM cluster naming (no skill embeddings)"
echo "eval_variant.sh ART              2 x (pairs the variant newly retrieves); run its pool step to see"
echo
echo "== offline, free"
echo "reports.sh                       direction comparison, judge panel, variant comparison, probe summaries"
