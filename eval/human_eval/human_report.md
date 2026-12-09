# Human evaluation report

## Decision

decision: subjective

**Final judge pair (gemma + granite)**

- author-author kappa: 0.288
- human-judge kappa: 0.352
- final-label kappa: 0.426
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
| omar vs prathyush | 400 | 56.5% | 0.288 [0.122, 0.452] | 0.446 |

Confusion matrix (rows omar, columns prathyush):

- omar = 0: 37, 5, 1
- omar = 1: 3, 118, 36
- omar = 2: 5, 124, 71

## Judges against authors

| judge or rule | n | omar: agreement, kappa | prathyush: agreement, kappa | mean kappa |
|---|---|---|---|---|
| gemma | 400 | 64.0%, 0.377 [0.164, 0.547] | 56.2%, 0.254 [0.084, 0.411] | 0.315 |
| granite | 400 | 63.2%, 0.386 [0.171, 0.580] | 66.5%, 0.393 [0.210, 0.557] | 0.389 |
| gemma + granite | 400 | 64.5%, 0.413 [0.193, 0.617] | 69.5%, 0.440 [0.253, 0.606] | 0.426 |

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
| B1+ | 0.719 [0.641, 0.780] | 0.400 [0.280, 0.510] | 0.653 [0.420, 0.870] |
| B2 | 0.839 [0.787, 0.891] | 0.530 [0.350, 0.710] | 0.713 [0.463, 0.913] |
| Full | 0.807 [0.754, 0.863] | 0.460 [0.290, 0.600] | 0.650 [0.400, 0.900] |

nDCG@10 gaps:

- B2-B1+: 0.120 [0.062, 0.182], p = 0.005
- Full-B2: -0.032 [-0.061, -0.000], p = 0.086
- Full-B1+: 0.088 [0.032, 0.145], p = 0.020

**omar, posting_to_resume** (9 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.715 [0.528, 0.888] | 0.456 [0.211, 0.711] | 0.661 [0.389, 0.911] |
| B2 | 0.906 [0.846, 0.956] | 0.689 [0.467, 0.867] | 0.694 [0.444, 0.917] |
| Full | 0.896 [0.845, 0.945] | 0.667 [0.444, 0.844] | 0.704 [0.444, 0.926] |

nDCG@10 gaps:

- B2-B1+: 0.191 [0.035, 0.366], p = 0.061
- Full-B2: -0.010 [-0.032, 0.013], p = 0.424
- Full-B1+: 0.181 [0.028, 0.346], p = 0.077

**prathyush, resume_to_posting** (10 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.715 [0.631, 0.786] | 0.260 [0.130, 0.410] | 0.467 [0.196, 0.742] |
| B2 | 0.775 [0.728, 0.824] | 0.240 [0.150, 0.330] | 0.548 [0.308, 0.790] |
| Full | 0.784 [0.723, 0.847] | 0.280 [0.160, 0.410] | 0.508 [0.300, 0.733] |

nDCG@10 gaps:

- B2-B1+: 0.060 [-0.019, 0.142], p = 0.218
- Full-B2: 0.009 [-0.022, 0.040], p = 0.616
- Full-B1+: 0.068 [-0.013, 0.146], p = 0.147

**prathyush, posting_to_resume** (9 queries)

| system | nDCG@10 | P@10 | MRR |
|---|---|---|---|
| B1+ | 0.548 [0.405, 0.664] | 0.189 [0.133, 0.244] | 0.333 [0.174, 0.533] |
| B2 | 0.781 [0.725, 0.831] | 0.333 [0.233, 0.433] | 0.701 [0.474, 0.926] |
| Full | 0.791 [0.731, 0.843] | 0.378 [0.289, 0.489] | 0.622 [0.389, 0.856] |

nDCG@10 gaps:

- B2-B1+: 0.233 [0.122, 0.371], p = 0.005
- Full-B2: 0.010 [-0.040, 0.053], p = 0.706
- Full-B1+: 0.243 [0.116, 0.398], p = 0.008

Kendall's tau-b of the system order under gemma+granite (takes only 1, 1/3, -1/3, -1; read it with the gaps):

- resume_to_posting: judge-vs-omar 1.000, judge-vs-prathyush 0.333, omar-vs-prathyush 0.333
- posting_to_resume: judge-vs-omar 1.000, judge-vs-prathyush 0.333, omar-vs-prathyush 0.333

## Fallback rule (D-13)

| rule | n | author kappa | human-judge kappa | decision | final-label kappa | meets 0.6 |
|---|---|---|---|---|---|---|
| gemma + granite | 400 | 0.288 | 0.352 | subjective | 0.426 | no |

## Notes

- a few queries: intervals over about ten queries per direction are wide and descriptive.
- pool of the three systems: nDCG pools the three final systems, so it differs from the five-system leaderboard.
