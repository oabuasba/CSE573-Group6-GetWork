# eval/plus: evaluation beyond the preliminary run

This folder holds the second round of evaluation that followed `eval/preliminary_results`:
judge labels, probe results, experiment leaderboards and reports. The scripts that produced it
are in `scripts/bash/eval_plus/` and `scripts/python/eval_plus/`; their README is the runbook.
No human labels were used. Every relevance label comes from LLM judges on ASU Voyager, so the
judges themselves were tested (sections 4 and 5).

Status as of 2026-12-01: complete, apart from human evaluation (deferred). The confirmation run on
the untouched test queries is in section 0.

## 0. Confirmation on the test queries (final result)

Chosen on the selection set, then run once on the 60 test queries (30 per direction) with the
new judge pair gemma + granite (min of two). 294 new pairs, 588 judge calls, none failed.
Job `jobs/confirm_test.json`, results `experiments/confirm_test/`.

| System | nDCG@10 | MRR | vs B2 record (95% CI) | Holm p |
|---|---|---|---|---|
| **B2 record** (fair baseline) | **0.819** | 0.570 | reference | |
| **Full `summary`** (chosen) | **0.809** | **0.586** | −0.010 [−0.025, +0.005] | 0.23 |
| B2 grouped (v7) | 0.786 | 0.553 | −0.033 [−0.058, −0.007] | 0.029 |
| Full v7 (header format) | 0.770 | 0.523 | −0.049 [−0.078, −0.023] | 0.002 |
| B1+ | 0.638 | 0.420 | −0.181 [−0.235, −0.131] | <0.001 |

Full `summary` against Full v7 on the same queries (paired): **+0.039 [+0.014, +0.066], p = 0.004**
(resume → posting +0.033, posting → resume +0.046).

1. **The format fix holds** on unseen queries and under a different judge pair: writing the taxonomy
   as one "Skill areas" line instead of headers lifts Full by about 0.04 nDCG, as on the selection
   set (+0.048).
2. **Full is level with the fair B2**: −0.010, not significant, with a higher MRR. Judge-based nDCG
   does not show a taxonomy gain; the judges reward the role more than the skills (section 5).
3. **The taxonomy's measurable benefit is in the judge-free substitution test** (section 4): Full
   treats a related skill swap as closer than an unrelated one; B2 in record order cannot.
4. **The fair baseline matters**: v7's B2 scored 0.033 higher than it should have against B2 in
   record order, because it borrowed the taxonomy's skill order.
5. **The ranking holds**: both embedding systems beat B1+ by a wide margin under the new judges.

## What was built

- **Experiment runner** (`experiment.py`): ranks any set of systems (a tree's B1+, B2 or Full,
  B1+ weight variants, score fusions) and judges only pairs nobody has labeled yet. On the
  baseline test queries it reproduces `preliminary_results/report.md` exactly.
- **Selection query set** (`select/sets.json`): 50 resumes and 50 postings that share no query
  with the dev, test or human sets. Variants are chosen on it; the test set is kept for one final
  confirmation.
- **Voyager Batch API tooling** (`batch_judge.py`, `batch_tasks.py`): judging, probes and document
  embeddings sent as batch jobs. Results are written in the same files as the direct-call tools.
- **Variant trees** (`artifacts_trial/`, not committed): B2 in record order, four Full text
  formats, top-2000 and top-3000 skills, k=30 clusters, and `summary` versions of those.
- **Judge checks without humans**: a multi-judge panel, judge probes, rubric comparison, a third
  to fifth judge family.
- **Judge-free tests**: the substitution test and explanation faithfulness.

## Results

### 1. System ranking: B2 > Full > B1+, under every judge

On the 1,286 test pairs, B2 and Full beat B1+ significantly in both directions under every judge
alone (5 models), the min-of-two rule, and the median and minimum of five judges (8 of 8
labelings). Full is below B2 in every labeling; the gap is significant in 2 of 8.
Report: `reports/judge_panel.md`.

### 2. The B2 baseline was contaminated, and Full's text format was its main weakness

v7's B2 listed skills in Full's cluster order, so part of the taxonomy leaked into the baseline.
With B2 in record order (the fair baseline) on the selection queries (nDCG@10; `experiments/variants/`):

| System | nDCG@10 vs B2 record | Holm p |
|---|---|---|
| B2 record + Full `summary` (fusion) | +0.001 | 1.0 |
| **B2 record** | reference | |
| Full `summary` (skills, then one "Skill areas" line) | −0.009 | 1.0 |
| Full `expand` (skills, then related skills from the same clusters) | −0.013 | 1.0 |
| B2 grouped (v7) | −0.028 | 0.16 |
| Full v7 (cluster header before each skill group) | −0.057 | 0.002 |

The v7 Full format costs about 0.06 nDCG. Writing the same taxonomy as one separate line
(`summary`) brings Full level with B2.

### 3. Skills retained and clusters: neither helps; the format was the problem

| Full, v7 header format | nDCG@10 vs B2 record | "Other" share (resumes / postings) |
|---|---|---|
| top 1,000 skills, k=10 (v7) | −0.057 | 34.7% / 46.2% |
| top 2,000, k=10 | −0.058 | 27.3% / 38.2% |
| top 3,000, k=10 | −0.064 | 23.6% / 33.5% |
| top 1,000, k=30 | −0.073 | 34.7% / 46.2% |

More skills shrink the "Other" bucket as intended, but in the header format the format penalty
dominates. The fair test is the same trees in the `summary` format:

| Full, `summary` format | nDCG@10 vs B2 record | Holm p |
|---|---|---|
| **top 1,000, k=10** | **−0.009** | 1.0 |
| top 2,000, k=10 | −0.016 | 0.52 |
| top 1,000, k=30 | −0.018 | 0.30 |
| top 3,000, k=10 | −0.019 | 0.24 |

The format recovers 0.04 to 0.05 nDCG for every tree, so the earlier top-N / k penalty came from
the header format. With the format fixed, more skills or more clusters gain nothing: the v7 taxonomy
(1,000 skills, k=10) stays best, though no difference is significant. The losses sit in the
posting → resume direction (top-3000 `summary` −0.036, Holm p 0.007); resume → posting all four
are within 0.004 of B2. "Chosen" in `jobs/confirm_test.json` stays `v7_ser_summary`.

### 4. Substitution test: the taxonomy gives related skills partial credit, B2 does not

Swapping one resume skill for a related one (React → Vue.js) or an unrelated one (React → Java),
six such pairs, 30 resumes each: share of the original top 10 that stays in the top 10. Near − far
is the difference (higher = the system treats related skills as closer). No judges involved.

| Tree | Full near − far | B2 near − far | Full minus B2 (p) |
|---|---|---|---|
| B2 in record order, Full in v7 format | +0.071 | +0.004 | +0.067 (0.0002) |
| Full `summary` | +0.036 | +0.004 | +0.032 (0.001) |
| v7 (B2 grouped) | +0.071 | +0.055 | +0.016 (0.21) |

Once B2 stops borrowing the taxonomy's order, it cannot tell React → Vue.js from React → Java;
Full can. Results: `probes/substitution/<tree>/summary.json`.

### 5. The judges: consistent, reject junk, but judge by role rather than skills

Probes on 100 items each (`probes/judge/summary.json`):

| Probe | gemma | llama |
|---|---|---|
| Same pair asked again: same label | 97% (κ 0.94) | 95% (κ 0.91) |
| Unrelated pair labeled 0 | 95% | 94% |
| Posting shown before the resume: same label | 89% | 64% |
| Pair labeled 2, posting's skills deleted from the resume: still 2 | 90% | 86% |

In the deletion probe, 78 of gemma's 90 label-2 rationales cite skills that were deleted from the
resume (the requests were checked: the skills were gone). The judges mostly reward a matching role
and fill in the posting's skills. This limits how far judge-based nDCG can show skill-level
improvements such as the taxonomy's, and is why the substitution test matters.

Rubric changes did not fix it: `judge_v3` lowered agreement (κ 0.547 → 0.362); `judge_v4`, which
tells the judge to credit only skills written in the resume, kept agreement (0.524) and raised the
lowered-label rate only from about 12% to 19%. The ranking is the same under all three rubrics.

### 6. Five judges

| κ | gemma | llama | granite | kimi | mimo |
|---|---|---|---|---|---|
| gemma | | 0.55 | 0.59 | **0.71** | 0.61 |
| llama | | | 0.50 | 0.51 | 0.42 |
| granite | | | | 0.58 | 0.60 |
| kimi | | | | | 0.66 |

Fleiss κ over five: 0.57. llama agrees least with every other judge and gives the most 2s;
gemma + kimi (κ 0.71) meet the project's κ ≥ 0.6 target, which gemma + llama (0.55) did not.
`mistral-large-4` was dropped: its reasoning could not be turned off and used the whole token
budget without an answer.

Deletion probe for every judge, on the same 100 pairs (all labeled 2 by gemma and llama; the
posting's skills deleted from the resume). The new judges were also shown the full resume
(`ablate_base`) so the drop is measured against their own label:

| Judge | 2 with full resume | Of those, lowered after deletion | Still-2 rationales citing a deleted skill as present | Unrelated pairs labeled 0 |
|---|---|---|---|---|
| gemma | 100* | 10% | 78 / 90 | 95% |
| llama | 100* | 14% | 68 / 86 | 94% |
| kimi | 82 | 20% | 40 / 69 | 96% |
| mimo | 58 | 33% | 32 / 40 | 96% |
| **granite** | 78 | **45%** | 39 / 43 | 97% |

\* the items were chosen as pairs both labeled 2.

**Decision: the judge pair is gemma + granite** (min of two), replacing llama. Granite reacts most to
missing skills (about 3 to 4 times as often as gemma and llama), had no failed calls and is the
fastest; its agreement with gemma (κ 0.59) is at the target. Kimi agrees more with gemma (0.71) but
reacts to missing skills little more than llama. No judge solves the problem fully: when a label
stays 2, the rationale still usually names deleted skills. Selection-set experiments stay on
gemma + llama so they remain comparable; the confirmation run (`jobs/confirm_test.json`) uses gemma +
granite, and granite's 1,286 test labels are already in `judges/granite41-30b/`. Jobs can now set
their judges with a `"judges"` list (`experiment.py`, `batch_judge.py`). Results:
`probes/model_<judge>/`, `reports/probes.md`.

### 7. Other answers

- **Directions** (selection set): the embedding systems' lead over B1+ is about twice as large
  when ranking resumes for a posting (B2 − B1+ 0.136 vs 0.246, p = 0.013). Full − B2 does not
  differ by direction.
- **Fusion** of B2, Full and B1+ never beat B2 (`experiments/fusion/`).
- **B1+ weights**: tuning does not change B1+ (best +0.005, p = 0.66), so the "B1+ untuned" caveat
  of the preliminary report can be dropped (`experiments/b1plus_weights/`).
- **Explanations** (40 agent explanations, rated by two judges): faithfulness 4.65 and 4.88 of 5;
  about 7.5% name a tool found in neither document. Only 35 to 40% of weak-match explanations
  mention a gap. The automatic hallucination check in `src/getwork/agent/grounding.py` counts
  common words ("WAS", "Role") as skills and needs a fix before its rate is reported.

## Still to do

1. ~~Choose the second judge~~: done, gemma + granite (section 6).
2. ~~Score the `summary` versions of top-2000, top-3000 and k=30~~: done, none beats plain `summary` (section 3).
3. ~~One confirmation run on the test queries~~: done (section 0).
4. Decisions for the system itself: make `summary` the Full format; fix the grounding check; have
   explanations name gaps on weak matches.

## Notes

- The seven batches submitted on 2026-11-24 were reported missing by Voyager (404) five days later
  and were resubmitted. Nothing collected earlier was affected.
- Files in `batches/` are the submission records (batch ids, request counts, results); the
  request files themselves are git-ignored and can be rebuilt.
