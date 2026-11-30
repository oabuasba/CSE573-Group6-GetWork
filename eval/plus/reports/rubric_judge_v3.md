==> uv run python scripts/python/eval_plus/judge_panel.py --base eval/plus/rubrics/judge_v3 --rubric-hash sha256:b71eaf2d8bd1 --out eval/plus/reports/rubric_judge_v3.json
# Judge panel (sha256:b71eaf2d8bd1, 1286 test pairs)

| Rater | Labeled | 0 | 1 | 2 |
|---|---|---|---|---|
| gemma4-31b-it | 1286 | 96 | 941 | 249 |
| llama4-maverick-17b | 1286 | 44 | 755 | 487 |

| Rater A | Rater B | n | Agree | Kappa | Quadratic kappa |
|---|---|---|---|---|---|
| gemma4-31b-it | llama4-maverick-17b | 1286 | 0.684 | 0.362 | 0.473 |

Fleiss kappa over 2 distinct models on 1286 shared pairs: 0.343

## resume_to_posting: nDCG@10 per labeling

| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |
|---|---|---|---|---|---|---|---|
| alone:gemma4-31b-it | 30 | 0 | 0.720 | 0.799 | 0.790 | -0.009 (0.677) | 0.079 (0.005) |
| alone:llama4-maverick-17b | 30 | 0 | 0.770 | 0.843 | 0.832 | -0.011 (0.472) | 0.073 (0.004) |
| min(gemma4-31b-it,llama4-maverick-17b) | 30 | 0 | 0.754 | 0.814 | 0.806 | -0.008 (0.695) | 0.060 (0.036) |

## posting_to_resume: nDCG@10 per labeling

| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |
|---|---|---|---|---|---|---|---|
| alone:gemma4-31b-it | 30 | 0 | 0.760 | 0.883 | 0.861 | -0.022 (0.135) | 0.123 (0.001) |
| alone:llama4-maverick-17b | 30 | 0 | 0.740 | 0.858 | 0.837 | -0.021 (0.044) | 0.119 (<0.001) |
| min(gemma4-31b-it,llama4-maverick-17b) | 30 | 0 | 0.770 | 0.892 | 0.870 | -0.021 (0.154) | 0.122 (<0.001) |

## Robustness (sign of the nDCG@10 gap across labelings)

- resume_to_posting Full-B2: positive under 0/3 labelings, p<0.05 under 0/3
- resume_to_posting B2-B1+: positive under 3/3 labelings, p<0.05 under 3/3
- resume_to_posting Full-B1+: positive under 3/3 labelings, p<0.05 under 3/3
- posting_to_resume Full-B2: positive under 0/3 labelings, p<0.05 under 1/3
- posting_to_resume B2-B1+: positive under 3/3 labelings, p<0.05 under 3/3
- posting_to_resume Full-B1+: positive under 3/3 labelings, p<0.05 under 3/3

wrote eval/plus/reports/rubric_judge_v3.json
