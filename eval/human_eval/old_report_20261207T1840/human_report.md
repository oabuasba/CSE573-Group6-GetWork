# Human evaluation report

## Decision

decision: subjective

**Final judge pair (gemma + granite)**

- author-author kappa: 0.072
- human-judge kappa: 0.130
- final-label kappa: 0.131
- final-label kappa meets 0.6: no
- rule decision: subjective

## Setup

- half: all
- exported pairs: 400
- labeled per author: omar 400, prathyush 400
- common pairs: 400
- queries: 19; complete queries: resume_to_posting 10, posting_to_resume 9
- final systems: B1+, B2 = B2 record, Full = Full summary (the final systems of one regenerated tree)
- mapping used (CC-6 id = name in topk.json): B1+ = B1+, B2 = B2, Full = Full

## Authors against each other

| pair | n | agreement | kappa | quadratic kappa |
|---|---|---|---|---|
| omar vs prathyush | 400 | 47.2% | 0.072 [-0.004, 0.148] | 0.029 |

Confusion matrix (rows omar, columns prathyush):

- omar = 0: 1, 20, 12
- omar = 1: 2, 119, 41
- omar = 2: 5, 131, 69

## Judges against authors

| judge or rule | n | omar: agreement, kappa | prathyush: agreement, kappa | mean kappa |
|---|---|---|---|---|
| gemma | 400 | 57.5%, 0.252 [0.082, 0.398] | 45.8%, 0.015 [-0.071, 0.103] | 0.133 |
| granite | 400 | 53.5%, 0.211 [0.038, 0.373] | 50.5%, 0.042 [-0.072, 0.157] | 0.126 |
| gemma + granite | 400 | 52.8%, 0.208 [0.041, 0.370] | 51.7%, 0.054 [-0.065, 0.172] | 0.131 |

## Ranking metrics

**gemma+granite, resume_to_posting** (10 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.740 [0.657, 0.806] | 0.290 [0.170, 0.410] | 0.621 [0.367, 0.858] |
| B2 | 0.821 [0.759, 0.883] | 0.340 [0.180, 0.520] | 0.550 [0.300, 0.800] |
| Full | 0.814 [0.760, 0.868] | 0.330 [0.170, 0.510] | 0.533 [0.317, 0.750] |

nDCG@10 gaps:

- B2-B1+: 0.080 [-0.005, 0.167], p = 0.118
- Full-B2: -0.007 [-0.044, 0.025], p = 0.715
- Full-B1+: 0.073 [-0.001, 0.148], p = 0.111

**gemma+granite, posting_to_resume** (9 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.624 [0.441, 0.792] | 0.189 [0.056, 0.344] | 0.411 [0.133, 0.711] |
| B2 | 0.914 [0.868, 0.957] | 0.467 [0.256, 0.678] | 0.722 [0.444, 1.000] |
| Full | 0.913 [0.872, 0.953] | 0.489 [0.278, 0.678] | 0.633 [0.344, 0.889] |

nDCG@10 gaps:

- B2-B1+: 0.290 [0.126, 0.467], p = 0.018
- Full-B2: -0.001 [-0.025, 0.021], p = 0.940
- Full-B1+: 0.289 [0.134, 0.456], p = 0.018

**omar, resume_to_posting** (10 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.739 [0.685, 0.785] | 0.400 [0.290, 0.500] | 0.667 [0.433, 0.883] |
| B2 | 0.795 [0.695, 0.882] | 0.530 [0.350, 0.710] | 0.713 [0.463, 0.913] |
| Full | 0.780 [0.700, 0.853] | 0.460 [0.290, 0.600] | 0.650 [0.400, 0.900] |

nDCG@10 gaps:

- B2-B1+: 0.056 [-0.017, 0.124], p = 0.180
- Full-B2: -0.015 [-0.054, 0.024], p = 0.472
- Full-B1+: 0.041 [-0.020, 0.098], p = 0.235

**omar, posting_to_resume** (9 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.834 [0.732, 0.934] | 0.544 [0.311, 0.767] | 0.722 [0.500, 0.944] |
| B2 | 0.857 [0.773, 0.941] | 0.656 [0.444, 0.833] | 0.694 [0.444, 0.917] |
| Full | 0.856 [0.768, 0.942] | 0.644 [0.433, 0.833] | 0.704 [0.444, 0.926] |

nDCG@10 gaps:

- B2-B1+: 0.023 [-0.042, 0.082], p = 0.502
- Full-B2: -0.001 [-0.024, 0.021], p = 0.795
- Full-B1+: 0.022 [-0.052, 0.091], p = 0.624

**prathyush, resume_to_posting** (10 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.752 [0.706, 0.793] | 0.300 [0.180, 0.420] | 0.556 [0.314, 0.800] |
| B2 | 0.781 [0.736, 0.825] | 0.310 [0.240, 0.380] | 0.648 [0.423, 0.870] |
| Full | 0.778 [0.723, 0.835] | 0.340 [0.230, 0.450] | 0.567 [0.392, 0.758] |

nDCG@10 gaps:

- B2-B1+: 0.029 [-0.027, 0.090], p = 0.381
- Full-B2: -0.003 [-0.040, 0.035], p = 0.906
- Full-B1+: 0.026 [-0.038, 0.090], p = 0.461

**prathyush, posting_to_resume** (9 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.731 [0.695, 0.770] | 0.278 [0.167, 0.400] | 0.496 [0.259, 0.745] |
| B2 | 0.745 [0.689, 0.797] | 0.256 [0.189, 0.322] | 0.608 [0.378, 0.849] |
| Full | 0.731 [0.671, 0.794] | 0.278 [0.200, 0.356] | 0.520 [0.302, 0.754] |

nDCG@10 gaps:

- B2-B1+: 0.014 [-0.062, 0.089], p = 0.742
- Full-B2: -0.013 [-0.059, 0.031], p = 0.579
- Full-B1+: 0.001 [-0.084, 0.086], p = 1.000

Kendall's tau-b of the system order under gemma+granite (takes only 1, 1/3, -1/3, -1; read it with the gaps):

- resume_to_posting: judge-vs-omar 1.000, judge-vs-prathyush 1.000, omar-vs-prathyush 1.000
- posting_to_resume: judge-vs-omar 1.000, judge-vs-prathyush 1.000, omar-vs-prathyush 1.000

## Fallback rule (D-13)

| rule | n | author kappa | human-judge kappa | decision | final-label kappa | meets 0.6 |
|---|---|---|---|---|---|---|
| gemma + granite | 400 | 0.072 | 0.130 | subjective | 0.131 | no |

## Notes

- a few queries: intervals over about ten queries per direction are wide and descriptive.
- pool of the three systems: nDCG pools the three final systems, so it differs from the five-system leaderboard.
