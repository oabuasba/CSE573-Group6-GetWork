==> uv run python scripts/python/eval_plus/judge_panel.py --base eval/preliminary_results --dir eval/plus/judges/granite41-30b --dir eval/plus/judges/kimi-k3-1-pro --dir eval/plus/judges/mimo-v2-6-pro --out eval/plus/reports/judge_panel.json
# Judge panel (sha256:87ecca1b14a7, 1286 test pairs)

| Rater | Labeled | 0 | 1 | 2 |
|---|---|---|---|---|
| gemma4-31b-it | 1286 | 126 | 688 | 472 |
| llama4-maverick-17b | 1286 | 125 | 582 | 579 |
| granite41-30b@granite41-30b | 1286 | 138 | 771 | 377 |
| kimi-k3-1-pro@kimi-k3-1-pro | 1285 | 126 | 769 | 390 |
| mimo-v2-6-pro@mimo-v2-6-pro | 1277 | 119 | 898 | 260 |

| Rater A | Rater B | n | Agree | Kappa | Quadratic kappa |
|---|---|---|---|---|---|
| gemma4-31b-it | llama4-maverick-17b | 1286 | 0.736 | 0.547 | 0.673 |
| gemma4-31b-it | granite41-30b@granite41-30b | 1286 | 0.771 | 0.591 | 0.700 |
| gemma4-31b-it | kimi-k3-1-pro@kimi-k3-1-pro | 1285 | 0.836 | 0.706 | 0.783 |
| gemma4-31b-it | mimo-v2-6-pro@mimo-v2-6-pro | 1277 | 0.789 | 0.609 | 0.699 |
| llama4-maverick-17b | granite41-30b@granite41-30b | 1286 | 0.707 | 0.500 | 0.641 |
| llama4-maverick-17b | kimi-k3-1-pro@kimi-k3-1-pro | 1285 | 0.713 | 0.507 | 0.631 |
| llama4-maverick-17b | mimo-v2-6-pro@mimo-v2-6-pro | 1277 | 0.664 | 0.421 | 0.558 |
| granite41-30b@granite41-30b | kimi-k3-1-pro@kimi-k3-1-pro | 1285 | 0.774 | 0.582 | 0.685 |
| granite41-30b@granite41-30b | mimo-v2-6-pro@mimo-v2-6-pro | 1277 | 0.795 | 0.595 | 0.686 |
| kimi-k3-1-pro@kimi-k3-1-pro | mimo-v2-6-pro@mimo-v2-6-pro | 1276 | 0.829 | 0.663 | 0.738 |

Fleiss kappa over 5 distinct models on 1276 shared pairs: 0.566

## resume_to_posting: nDCG@10 per labeling

| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |
|---|---|---|---|---|---|---|---|
| alone:gemma4-31b-it | 30 | 0 | 0.723 | 0.828 | 0.796 | -0.032 (0.153) | 0.105 (0.002) |
| alone:llama4-maverick-17b | 30 | 0 | 0.749 | 0.851 | 0.831 | -0.020 (0.254) | 0.103 (<0.001) |
| alone:granite41-30b@granite41-30b | 30 | 0 | 0.721 | 0.835 | 0.828 | -0.008 (0.640) | 0.114 (<0.001) |
| alone:kimi-k3-1-pro@kimi-k3-1-pro | 30 | 1 | 0.729 | 0.825 | 0.813 | -0.012 (0.548) | 0.095 (0.002) |
| alone:mimo-v2-6-pro@mimo-v2-6-pro | 30 | 6 | 0.741 | 0.852 | 0.811 | -0.041 (0.035) | 0.111 (<0.001) |
| min(gemma4-31b-it,llama4-maverick-17b) | 30 | 0 | 0.703 | 0.820 | 0.783 | -0.037 (0.095) | 0.117 (<0.001) |
| median(5 models) | 30 | 7 | 0.724 | 0.843 | 0.810 | -0.034 (0.077) | 0.120 (<0.001) |
| min(5 models) | 30 | 7 | 0.710 | 0.816 | 0.769 | -0.047 (0.033) | 0.106 (0.004) |

## posting_to_resume: nDCG@10 per labeling

| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |
|---|---|---|---|---|---|---|---|
| alone:gemma4-31b-it | 30 | 0 | 0.644 | 0.842 | 0.803 | -0.038 (0.147) | 0.197 (<0.001) |
| alone:llama4-maverick-17b | 30 | 0 | 0.658 | 0.815 | 0.800 | -0.015 (0.376) | 0.156 (<0.001) |
| alone:granite41-30b@granite41-30b | 30 | 0 | 0.609 | 0.812 | 0.796 | -0.016 (0.531) | 0.203 (<0.001) |
| alone:kimi-k3-1-pro@kimi-k3-1-pro | 30 | 0 | 0.664 | 0.833 | 0.812 | -0.021 (0.343) | 0.169 (<0.001) |
| alone:mimo-v2-6-pro@mimo-v2-6-pro | 30 | 3 | 0.688 | 0.873 | 0.848 | -0.026 (0.318) | 0.186 (<0.001) |
| min(gemma4-31b-it,llama4-maverick-17b) | 30 | 0 | 0.639 | 0.834 | 0.798 | -0.036 (0.164) | 0.195 (<0.001) |
| median(5 models) | 30 | 3 | 0.655 | 0.848 | 0.826 | -0.022 (0.344) | 0.193 (<0.001) |
| min(5 models) | 30 | 3 | 0.641 | 0.840 | 0.817 | -0.023 (0.401) | 0.199 (<0.001) |

## Robustness (sign of the nDCG@10 gap across labelings)

- resume_to_posting Full-B2: positive under 0/8 labelings, p<0.05 under 2/8
- resume_to_posting B2-B1+: positive under 8/8 labelings, p<0.05 under 8/8
- resume_to_posting Full-B1+: positive under 8/8 labelings, p<0.05 under 8/8
- posting_to_resume Full-B2: positive under 0/8 labelings, p<0.05 under 0/8
- posting_to_resume B2-B1+: positive under 8/8 labelings, p<0.05 under 8/8
- posting_to_resume Full-B1+: positive under 8/8 labelings, p<0.05 under 8/8

wrote eval/plus/reports/judge_panel.json
