#!/usr/bin/env bash
# Offline: rebuild every eval_plus report from what is on disk (no model calls, safe to run any time).
#   reports/directions.md    direction comparison of the baseline (resume->posting vs posting->resume)
#   reports/judge_panel.md   agreement and ranking robustness over every judge folder in eval/plus/judges
#   reports/rubric_<stem>.md the same panel under each rubric in eval/plus/rubrics
#   reports/variants.md      every evaluated variant in eval/plus/runs against the baseline
#   reports/probes.md        judge probe, substitution and explanation summaries that exist
# Usage: bash scripts/bash/eval_plus/reports.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
R="$PLUS_DIR/reports"; mkdir -p "$R"
offline uv run python "$PY/direction_gaps.py" --dir "$BASE_EVAL" --out "$R/directions.json" > "$R/directions.md"
dirs=(); for d in "$PLUS_DIR"/judges/*/; do [[ -d "$d/judges" ]] && dirs+=(--dir "${d%/}"); done
offline uv run python "$PY/judge_panel.py" --base "$BASE_EVAL" ${dirs[@]+"${dirs[@]}"} --out "$R/judge_panel.json" > "$R/judge_panel.md"
for d in "$PLUS_DIR"/rubrics/*/; do
  [[ -f "$d/rubric_frozen.json" && -f "$d/labels_judge.parquet" ]] || continue
  stem="$(basename "$d")"
  hash="$(python3 -c "import json;print(json.load(open('$d/rubric_frozen.json'))['rubric_hash'])")"
  offline uv run python "$PY/judge_panel.py" --base "${d%/}" --rubric-hash "$hash" --out "$R/rubric_$stem.json" > "$R/rubric_$stem.md"
done
runs=(); for d in "$PLUS_DIR"/runs/*/; do [[ -f "$d/labels_judge.parquet" ]] && runs+=(--run "$(basename "$d")=${d%/}"); done
if (( ${#runs[@]} )); then
  offline uv run python "$PY/compare_runs.py" --base "$BASE_EVAL" "${runs[@]}" --out "$R/variants.json" > "$R/variants.md"
else
  note "no evaluated variants in $PLUS_DIR/runs yet"
fi
{
  echo "# Probe summaries"
  for f in "$PLUS_DIR"/probes/judge/summary.json "$PLUS_DIR"/probes/judge_*/summary.json "$PLUS_DIR"/probes/model_*/summary.json "$PLUS_DIR"/probes/substitution/*/summary.json "$PLUS_DIR"/probes/explanations/summary.json; do
    [[ -f "$f" ]] || continue
    echo; echo "## $f"; echo; echo '```json'; cat "$f"; echo '```'
  done
} > "$R/probes.md"
note "reports in $R"
ls -1 "$R"
