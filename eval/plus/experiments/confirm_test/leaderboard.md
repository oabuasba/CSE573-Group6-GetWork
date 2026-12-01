# Experiment: confirm_test (test queries, reference B2 record)

Judges (min of two): gemma4-31b-it + granite41-30b

ONE confirmation on the untouched test queries, after choosing on the selection set. Judges: gemma4-31b-it + granite41-30b (min of two). Granite replaces llama because it was the most skill-sensitive judge in the deletion probe (lowered 45% of its 2s when the posting's skills were deleted from the resume, vs 10-20% for gemma, llama and kimi) and agrees with gemma at kappa 0.59. Edit 'Chosen' to point at the winning tree/system (or fusion) before running, and do not iterate on this file: every extra look at the test set weakens the result.

## both

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B2 record | 0.819 | 0.343 | 0.570 | reference | | |  |
| Chosen | 0.809 | 0.332 | 0.586 | -0.010 | [-0.025, 0.005] | 0.225 | 0.225 |
| B2 | 0.786 | 0.320 | 0.553 | -0.033 | [-0.058, -0.007] | 0.014 | 0.029 |
| Full | 0.770 | 0.302 | 0.523 | -0.049 | [-0.078, -0.023] | <0.001 | 0.002 |
| B1+ | 0.638 | 0.188 | 0.420 | -0.181 | [-0.235, -0.131] | <0.001 | <0.001 |

## resume_to_posting

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B2 record | 0.810 | 0.433 | 0.608 | reference | | |  |
| Chosen | 0.808 | 0.420 | 0.655 | -0.002 | [-0.024, 0.018] | 0.830 | 0.830 |
| B2 | 0.783 | 0.390 | 0.606 | -0.027 | [-0.063, 0.007] | 0.158 | 0.316 |
| Full | 0.774 | 0.377 | 0.598 | -0.036 | [-0.069, -0.003] | 0.043 | 0.128 |
| B1+ | 0.686 | 0.253 | 0.541 | -0.124 | [-0.179, -0.071] | <0.001 | 0.002 |

## posting_to_resume

| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |
|---|---|---|---|---|---|---|---|
| B2 record | 0.828 | 0.253 | 0.533 | reference | | |  |
| Chosen | 0.811 | 0.243 | 0.516 | -0.017 | [-0.038, 0.003] | 0.144 | 0.144 |
| B2 | 0.789 | 0.250 | 0.501 | -0.039 | [-0.075, -0.002] | 0.045 | 0.090 |
| Full | 0.766 | 0.227 | 0.448 | -0.062 | [-0.109, -0.019] | 0.009 | 0.027 |
| B1+ | 0.590 | 0.123 | 0.299 | -0.237 | [-0.325, -0.156] | <0.001 | <0.001 |

