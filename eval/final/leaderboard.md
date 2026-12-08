# Experiment: final (test queries, reference B2)

Judges (min of two): gemma4-31b-it + granite41-30b

Final run: B1+, B2 (record order) and Full (summary format) of one tree on the pinned test queries, frozen judge_v1 rubric, judges gemma and granite.

## both

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B2 | 0.853 | 0.395 | 0.640 | reference | | |  |
| Full | 0.847 | 0.377 | 0.633 | -0.006 | [-0.025, 0.012] | 0.536 | 0.536 |
| B1+ | 0.676 | 0.207 | 0.401 | -0.177 | [-0.231, -0.128] | <0.001 | <0.001 |

## resume_to_posting

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B2 | 0.837 | 0.427 | 0.646 | reference | | |  |
| Full | 0.821 | 0.393 | 0.632 | -0.015 | [-0.036, 0.006] | 0.167 | 0.167 |
| B1+ | 0.709 | 0.253 | 0.541 | -0.127 | [-0.184, -0.073] | <0.001 | <0.001 |

## posting_to_resume

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| Full | 0.873 | 0.360 | 0.635 | 0.003 | [-0.028, 0.035] | 0.856 | 0.856 |
| B2 | 0.870 | 0.363 | 0.634 | reference | | |  |
| B1+ | 0.643 | 0.160 | 0.262 | -0.227 | [-0.315, -0.150] | <0.001 | <0.001 |

