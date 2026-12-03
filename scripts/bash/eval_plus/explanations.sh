#!/usr/bin/env bash
# Explanation faithfulness: the chat agent explains N_GOOD good and N_WEAK weak Full matches from the
# baseline's test rankings, both judge models rate each explanation 1-5 and list unsupported claims, and
# the automatic check counts skills named in neither document (hallucination rate).
# Cost: (N_GOOD + N_WEAK) agent turns (1 to 4 calls each, on your VOYAGER_MODEL) plus 2 rater calls each
# (default 20 + 20: about 40 to 160 agent calls and 80 rater calls).
# Usage: USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/explanations.sh
#        STAGE=rate ... re-rates existing explanations; STAGE=summary is offline
# Optional: N_GOOD, N_WEAK, QUESTION, RATERS (comma list), AGENT_MODEL
# Output: eval/plus/probes/explanations/{explanations.jsonl,ratings/,summary.json} (re-running resumes)
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ARGS=(--stage "${STAGE:-all}" --base "$BASE_EVAL" --artifacts-dir "$BASE_ART"
      --out-dir "${OUT:-$PLUS_DIR/probes/explanations}" --n-good "${N_GOOD:-20}" --n-weak "${N_WEAK:-20}")
[[ -n "${QUESTION:-}" ]] && ARGS+=(--question "$QUESTION")
[[ -n "${RATERS:-}" ]] && ARGS+=(--raters "$RATERS")
[[ -n "${AGENT_MODEL:-}" ]] && ARGS+=(--agent-model "$AGENT_MODEL")
offline uv run python "$PY/explanations.py" "${ARGS[@]}" --dry-run
[[ "${STAGE:-all}" == "summary" ]] || require_voyager
step env USER_RUN_VOYAGER=1 uv run python "$PY/explanations.py" "${ARGS[@]}"
