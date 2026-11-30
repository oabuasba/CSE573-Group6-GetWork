# eval/plus: evaluation beyond the preliminary run

This folder holds the second round of evaluation that followed `eval/preliminary_results`:
judge labels, probe results, experiment leaderboards and reports. The scripts that produced it
are in `scripts/bash/eval_plus/` and `scripts/python/eval_plus/`; their README is the runbook.
No human labels were used. Every relevance label comes from LLM judges on ASU Voyager, so the
judges themselves were tested (sections 4 and 5).

Status as of 2026-11-30. Two results are still running: the deletion probe for the three new
judges, and the top-N / k trees in the `summary` Full format (section 3).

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

### 3. Skills retained and clusters (in progress)

| Full, v7 header format | nDCG@10 vs B2 record | "Other" share (resumes / postings) |
|---|---|---|
| top 1,000 skills, k=10 (v7) | −0.057 | 34.7% / 46.2% |
| top 2,000, k=10 | −0.058 | 27.3% / 38.2% |
| top 3,000, k=10 | −0.064 | 23.6% / 33.5% |
| top 1,000, k=30 | −0.073 | 34.7% / 46.2% |

More skills shrink the "Other" bucket as intended, but in the header format the format penalty
dominates: k=30 is worst, consistent with more headers per document hurting. The fair test, these
three trees in the `summary` format, is being embedded.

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
The deletion probe for the three new judges is running. `mistral-large-4` was dropped: its
reasoning could not be turned off and used the whole token budget without an answer.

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

1. Collect the new judges' deletion probes; adopt the most skill-aware judge (or gemma + kimi on
   agreement) as the second judge.
2. Score the `summary` versions of top-2000, top-3000 and k=30 (`jobs/variants.json`).
3. One confirmation run on the test queries (`jobs/confirm_test.json`) with the chosen judges and
   Full `summary` against B2 record.
4. Decisions for the system itself: make `summary` the Full format; fix the grounding check; have
   explanations name gaps on weak matches.

## Notes

- The seven batches submitted on 2026-11-24 were reported missing by Voyager (404) five days later
  and were resubmitted. Nothing collected earlier was affected.
- Files in `batches/` are the submission records (batch ids, request counts, results); the
  request files themselves are git-ignored and can be rebuilt.
