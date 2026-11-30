==> uv run python scripts/python/eval_plus/judge_panel.py --base eval/plus/rubrics/judge_v4 --rubric-hash sha256:d0d5c5f5944b --out eval/plus/reports/rubric_judge_v4.json
# Judge panel (sha256:d0d5c5f5944b, 1286 test pairs)

| Rater | Labeled | 0 | 1 | 2 |
|---|---|---|---|---|
| gemma4-31b-it | 1286 | 94 | 790 | 402 |
| llama4-maverick-17b | 1286 | 118 | 637 | 531 |

| Rater A | Rater B | n | Agree | Kappa | Quadratic kappa |
|---|---|---|---|---|---|
| gemma4-31b-it | llama4-maverick-17b | 1286 | 0.733 | 0.524 | 0.638 |

Fleiss kappa over 2 distinct models on 1286 shared pairs: 0.518

## resume_to_posting: nDCG@10 per labeling

| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |
|---|---|---|---|---|---|---|---|
| alone:gemma4-31b-it | 30 | 0 | 0.724 | 0.827 | 0.813 | -0.014 (0.433) | 0.102 (<0.001) |
| alone:llama4-maverick-17b | 30 | 0 | 0.754 | 0.838 | 0.830 | -0.008 (0.590) | 0.084 (0.003) |
| min(gemma4-31b-it,llama4-maverick-17b) | 30 | 0 | 0.714 | 0.811 | 0.799 | -0.012 (0.531) | 0.097 (0.001) |

## posting_to_resume: nDCG@10 per labeling

| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |
|---|---|---|---|---|---|---|---|
| alone:gemma4-31b-it | 30 | 0 | 0.692 | 0.875 | 0.827 | -0.048 (0.038) | 0.183 (<0.001) |
| alone:llama4-maverick-17b | 30 | 0 | 0.670 | 0.851 | 0.823 | -0.028 (0.130) | 0.181 (<0.001) |
| min(gemma4-31b-it,llama4-maverick-17b) | 30 | 0 | 0.670 | 0.873 | 0.829 | -0.044 (0.070) | 0.203 (<0.001) |

## Robustness (sign of the nDCG@10 gap across labelings)

- resume_to_posting Full-B2: positive under 0/3 labelings, p<0.05 under 0/3
- resume_to_posting B2-B1+: positive under 3/3 labelings, p<0.05 under 3/3
- resume_to_posting Full-B1+: positive under 3/3 labelings, p<0.05 under 3/3
- posting_to_resume Full-B2: positive under 0/3 labelings, p<0.05 under 1/3
- posting_to_resume B2-B1+: positive under 3/3 labelings, p<0.05 under 3/3
- posting_to_resume Full-B1+: positive under 3/3 labelings, p<0.05 under 3/3

wrote eval/plus/reports/rubric_judge_v4.json
