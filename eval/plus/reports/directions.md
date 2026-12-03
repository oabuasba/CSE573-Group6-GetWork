==> uv run python scripts/python/eval_plus/direction_gaps.py --dir eval/preliminary_results --out eval/plus/reports/directions.json
# Direction comparison (eval/preliminary_results)

| Gap | Metric | resume->posting | posting->resume | Difference | 95% CI | p |
|---|---|---|---|---|---|---|
| Full-B2 | nDCG@10 | -0.037 | -0.036 | -0.001 | [-0.061, 0.064] | 0.978 |
| Full-B2 | P@10 | -0.060 | -0.023 | -0.037 | [-0.123, 0.053] | 0.471 |
| Full-B2 | MRR | -0.004 | -0.051 | 0.048 | [-0.080, 0.182] | 0.491 |
| Full-B2 | P@5 | -0.067 | -0.060 | -0.007 | [-0.107, 0.100] | 1.000 |
| B2-B1+ | nDCG@10 | 0.117 | 0.195 | -0.078 | [-0.187, 0.025] | 0.152 |
| B2-B1+ | P@10 | 0.167 | 0.147 | 0.020 | [-0.093, 0.130] | 0.780 |
| B2-B1+ | MRR | 0.041 | 0.146 | -0.105 | [-0.315, 0.107] | 0.343 |
| B2-B1+ | P@5 | 0.160 | 0.160 | 0.000 | [-0.133, 0.133] | 1.000 |
| Full-B1+ | nDCG@10 | 0.080 | 0.159 | -0.079 | [-0.177, 0.015] | 0.119 |
| Full-B1+ | P@10 | 0.107 | 0.123 | -0.017 | [-0.127, 0.090] | 0.813 |
| Full-B1+ | MRR | 0.037 | 0.095 | -0.057 | [-0.265, 0.146] | 0.592 |
| Full-B1+ | P@5 | 0.093 | 0.100 | -0.007 | [-0.127, 0.113] | 1.000 |

| System | Metric | resume->posting | posting->resume |
|---|---|---|---|
| B1+ | nDCG@10 | 0.703 | 0.639 |
| B1+ | P@10 | 0.340 | 0.167 |
| B2 | nDCG@10 | 0.820 | 0.834 |
| B2 | P@10 | 0.507 | 0.313 |
| Full | nDCG@10 | 0.783 | 0.798 |
| Full | P@10 | 0.447 | 0.290 |

wrote eval/plus/reports/directions.json
