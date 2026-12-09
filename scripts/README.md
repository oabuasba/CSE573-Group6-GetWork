# Scripts

- `bash/`: pipeline and evaluation drivers (`run_pipeline.sh`, `run_evaluation.sh`,
  `run_evaluation_preliminary.sh`, `match_random.sh`). Run from anywhere as
  `bash scripts/bash/<name>.sh`; each script changes to the repo root itself.
- `bash/eval_plus/`: further evaluation without human labels (variant sweeps over top-N skills,
  k and B2 order, a third judge, rubric sensitivity, judge probes, the substitution test and
  explanation faithfulness); see `bash/eval_plus/README.md`. Python parts in `python/eval_plus/`.
- `python/other/`: `peek_dev_metrics.py`, a read-only look at dev-stage judge metrics.
- `python/final_run/`: `pin_queries.py` and `plan_tree.py` (final-run setup), `check_final.py` (readiness
  check of `eval/final`) and `recompute_final.py` (offline recomputation of the final table from the saved
  top-10 lists and judge labels).
- `python/human_eval/`: `judge_table.py`; `bash/human_eval/judge_human_pairs.sh` judges the human-check pairs.
