# Experiment: final_kimi (test queries, reference B2)

Judges (min of two): gemma4-31b-it + kimi-k3-1-pro

Final run: B1+, B2 (record order) and Full (summary format) of one tree on the pinned test queries, frozen judge_v1 rubric, judges gemma and kimi.

## both

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B1+ | 0.583 | 0.190 | 0.373 | 0.067 | [-0.008, 0.144] | 0.095 | 0.190 |
| B2 | 0.516 | 0.237 | 0.460 | reference | | |  |
| Full | 0.505 | 0.208 | 0.451 | -0.011 | [-0.045, 0.022] | 0.538 | 0.538 |

## resume_to_posting

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B1+ | 0.754 | 0.307 | 0.588 | 0.105 | [0.022, 0.195] | 0.022 | 0.044 |
| B2 | 0.649 | 0.373 | 0.617 | reference | | |  |
| Full | 0.634 | 0.330 | 0.605 | -0.015 | [-0.059, 0.028] | 0.534 | 0.534 |

## posting_to_resume

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B1+ | 0.412 | 0.073 | 0.157 | 0.029 | [-0.098, 0.152] | 0.662 | 1.000 |
| B2 | 0.383 | 0.100 | 0.303 | reference | | |  |
| Full | 0.375 | 0.087 | 0.297 | -0.008 | [-0.058, 0.043] | 0.772 | 1.000 |

Note: unlabeled pooled pairs (failed judge calls, counted as 0): {'resume_to_posting': 152, 'posting_to_resume': 463}. Re-run to retry them.
