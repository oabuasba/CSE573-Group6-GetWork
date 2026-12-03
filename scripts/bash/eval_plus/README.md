# eval_plus: more evaluation without human labels

Scripts for the next round of evaluation. Each one builds on the preliminary run
(`eval/preliminary_results`, artifacts `data/pipeline_run_v7`) and only reads those two folders.
New artifact trees go to `artifacts_trial/` (git-ignored), and new eval output goes to `eval/plus/`.

Safety: every script that calls Voyager refuses to start unless you set `USER_RUN_VOYAGER=1`
yourself. `DRY_RUN=1` prints the steps without running them. The Python scripts also take
`--dry-run`, which prints call counts. No script reads `.env` itself; the existing clients do,
exactly as `evaluate judge` and `doc-embed embed` already do. Run `bash scripts/bash/eval_plus/plan.sh`
(offline) to see every script's cost.

## What each script answers

| Script | Question | Voyager cost |
|---|---|---|
| `build_b2record.sh` | Fair baseline: B2 without Full's cluster order (in v7 the two embed identical skill lists) | ~19k B2 embeddings |
| `build_topn.sh N [CONFIG]` | Skills retained: does keeping more skills (fewer in "Other") help Full? | N skill embeddings, naming, ~19k Full embeddings |
| `build_k.sh CONFIG` | Clusters: does a different k help? Reuses the v7 skill vectors | naming, ~19k Full embeddings |
| `eval_variant.sh ART` | Scores a built tree on the baseline's test queries and reuses every paid label | 2 x newly retrieved pairs |
| `sweep.sh` | Builds and evaluates a list of variants, then compares them | sum of the above |
| `third_judge.sh MODEL FAMILY` | Judge models: does a third family agree, and does the ranking survive it? | 1286 calls |
| `repeat_judge.sh [N]` | Noise floor: how often a judge disagrees with itself | 2N calls |
| `rubric_sensitivity.sh RUBRIC` | Judge prompts: does the system ranking change with the rubric (all test pairs)? | up to 2572 calls |
| `judge_probes.sh` | Judge sanity: order swap, repeat, unrelated pairs (should be 0), skills deleted (should drop) | 800 calls |
| `substitution.sh [ART]` | Substitution test: React to Vue.js vs React to Java, and 5 more pairs | ~1080 embeddings |
| `explanations.sh` | Explanation faithfulness: 1 to 5 ratings and hallucination rates | ~40-160 agent calls + 80 rater calls |
| `list_models.sh` | Which models could serve as a third judge | 1 request |
| `reports.sh` | Offline: rebuilds every report in `eval/plus/reports/` | none |
| `plan.sh` | Offline: shows what everything costs | none |

The direction question (resume to posting vs. posting to resume) needs no calls:
`reports.sh` writes it to `eval/plus/reports/directions.md`.

## Suggested order

```
bash scripts/bash/eval_plus/plan.sh                                      # offline
bash scripts/bash/eval_plus/reports.sh                                   # offline: directions + 2-judge panel
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/judge_probes.sh           # are the judges sane?
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/list_models.sh            # pick a third family
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/third_judge.sh MODEL FAMILY
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_b2record.sh         # before any sweep
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/eval_variant.sh artifacts_trial/v7_b2record
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/sweep.sh                  # top:2000 top:3000 k:kmeans-02/04/05
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/substitution.sh           # and again on the best variant's tree
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/explanations.sh
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/rubric_sensitivity.sh src/getwork/evaluation/prompts/judge_v3.md
bash scripts/bash/eval_plus/reports.sh
```

## Finding changes that improve the results: the experiment loop

`experiments.sh` is an unattended batch runner. It runs a list of job files. Each job ranks a set
of candidate systems, judges only the pairs nobody has labeled yet (with the same judges, rubric
and row files as `evaluate judge`, so every label is reused afterwards), and writes a leaderboard
to `eval/plus/experiments/<job>/leaderboard.md`. The leaderboard has nDCG@10, P@10 and MRR, each
system's paired difference from a reference system, and Holm-adjusted p values.

Choose on one query set and confirm on another. Jobs run on a *selection* set of 50 + 50 queries
(`make_select_set.py`, created automatically) that shares no query with the dev, test or human
sets. Choose the winning change there. Then run `jobs/confirm_test.json` **once** on the untouched
test set. Picking among many variants on the test queries would overstate the winner.

| Job | What it compares | Needs |
|---|---|---|
| `jobs/fusion.json` | B2, Full and B1+ alone and combined (z-score weighted sums, reciprocal-rank fusion) | v7 only |
| `jobs/b1plus_weights.json` | B1+ weight variants (the preliminary B1+ is untuned) | v7 only |
| `jobs/variants.json` | Full of every rebuilt tree against B2 in record order; unbuilt trees are skipped | `build_b2record.sh`, then any builds |
| `jobs/confirm_test.json` | the chosen system against v7 on the test set (edit "Chosen" first) | the chosen tree |

New builds for `variants.json`:

| Script | Idea tested |
|---|---|
| `build_relabel_llm.sh` | an LLM places unknown skills in clusters instead of "Other" (~1,100 calls per source) |
| `build_serialization.sh FORMAT` | the same taxonomy written differently in the Full text: `no_other`, `summary`, `areas_first`, `expand` (`headers` = v7, the control) |
| `build_topn.sh`, `build_k.sh` | as above |

```
DRY_RUN=1 bash scripts/bash/eval_plus/experiments.sh                     # new pairs per job, no calls
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/experiments.sh            # fusion + B1+ weights (v7 only)
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_b2record.sh
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_serialization.sh summary   # likewise expand, no_other, ...
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/build_relabel_llm.sh
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/experiments.sh scripts/python/eval_plus/jobs/variants.json
# after choosing: edit jobs/confirm_test.json, then once
USER_RUN_VOYAGER=1 bash scripts/bash/eval_plus/experiments.sh scripts/python/eval_plus/jobs/confirm_test.json
```

Cost: a fresh selection set starts unlabeled. The first job needs about 2,500 new pairs (2 judge
calls each; at the measured 3.4 s + 0.9 s per pair, roughly 3 hours at 4 workers). Later jobs
reuse those labels, and a variant pays only for the pairs its top 10 adds.
`SELECT_RESUMES=30 SELECT_POSTINGS=30` makes the selection set about 40% cheaper but less
sensitive. `MAX_NEW_PAIRS` (default 3000) skips a job that would cost more than that.
A job file is plain JSON (format in `experiment.py`'s docstring), so trying a new idea is one
more entry: another fusion weight, another tree, another B1+ weight.

### Batch mode (Voyager Batch API, recommended for large jobs)

`batch_jobs.sh` sends a job's unlabeled pairs as Voyager batch jobs
(https://docs.rc.asu.edu/ai/api/batches) instead of hours of direct calls. `submit` returns right
away, and Voyager runs the batches on spare capacity. `collect` stores the results in the same
label store as `experiments.sh`, in the exact `evaluate judge` row format. It then retries any
pair the batch did not label with direct calls and writes the leaderboards. It is safe to stop
and rerun.

```
DRY_RUN=1 bash scripts/bash/eval_plus/batch_jobs.sh submit                   # request files, sizes; no upload
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_jobs.sh submit
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_jobs.sh status
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_jobs.sh collect
```

`submit` takes the union of all jobs' unlabeled pairs, so shared pairs are judged once. Both
v7-only jobs together need 3,586 pairs: 2 files (one per judge) of about 42 MB each. It also skips
pairs already waiting in another open submission. A job whose trees are not built yet is left
out. `voyager_batch.py` is the 3-request smoke test of the same path.

### More batch work to run alongside (`batch_more.sh`)

Voyager runs up to 10 batches at once per key, and the experiment batches use 2. These fill the
rest. Each one writes its results where the direct-call scripts already look, so the reports
work unchanged.

| Command | Batches | Requests | Result |
|---|---|---|---|
| `batch_more.sh embed` | 1 | ~2,970 (94,915 texts) | Prepares `v7_b2record` and the 4 `v7_ser_*` trees offline, then fills their embedding caches. After `collect`, `finish_trees.sh` runs `doc-embed embed` (no new embeddings) and `retrieve run`; then `variants.json` can run |
| `batch_more.sh probes` | 2 | 800 | Judge probes; `collect` writes `eval/plus/probes/judge/summary.json` |
| `batch_more.sh rubric [FILE]` | 2 | ~2,570 | judge_v3 (default) on all test pairs; `collect` rebuilds that folder's labels and metrics; `reports.sh` adds a ranking-robustness report |
| `batch_more.sh repeat [N]` | 2 | 2N | Test-retest noise floor (appears in `judge_panel.md`) |
| `batch_more.sh third MODEL FAMILY` | 1 | 1,286 | A third judge family (pick one with `list_models.sh`) |
| `batch_more.sh rubric-probes [FILE]` | 2 | 600 | The skill-deletion probe with a full-resume control, plus unrelated pairs, under another rubric (default `judge_v4.md`, which asks the judges to credit only skills written in the resume) |
| `batch_more.sh all` | 5 | ~6,340 | `embed` + `probes` + `rubric` |

```
DRY_RUN=1 bash scripts/bash/eval_plus/batch_more.sh all                       # offline prep + request files, no upload
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_more.sh all
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_more.sh status
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/batch_more.sh collect
USER_RUN_VOYAGER=1 ENV_FILE=.env bash scripts/bash/eval_plus/finish_trees.sh   # after the embed batch is collected
```

Top-N, k and LLM-relabel builds take `PREPARE_ONLY=1`. They run their few direct LLM steps (skill
embeddings, cluster naming, relabeling), then stop before the document embeddings, which
`batch_more.sh embed` sends as a batch for every prepared tree.

Every submit counts the open batches of all submissions and refuses to go past 10
(`--allow-queue` overrides). Work already waiting in an open batch is never sent twice.

## Reading the reports

- `judge_panel.md` holds the main human-free evidence. For each labeling (each judge alone,
  min-of-two, median of three), it shows per-system nDCG@10 and the Full-B2 and B2-B1+ gaps.
  A "Robustness" list counts how many labelings give each gap the same sign. A conclusion that
  holds under every judge does not depend on any one judge's bias. A repeat run's kappa with
  the original is the ceiling for inter-judge kappa.
- `variants.md` lists each variant's top-N, k and "Other" share, then compares Full and B2
  against the baseline query by query on shared labels and a shared pool (paired test). The
  Full row tells you whether a variant improved the taxonomy system.
- In `probes/judge/summary.json`, `negative.false_positive_rate_label2` should be near 0, and
  `ablate.still_2_rate` should be low. `swap.agree_with_original` measures order sensitivity.
- In `probes/substitution/<tree>/summary.json`, `near_minus_far` should be positive for Full
  and B2 and about 0 for B1+. `taxonomy_effect_full_minus_b2` > 0 means the cluster labels add
  something the embedding model does not already know. `identity_cosine_min` must be about 1.0,
  or the live embedding differs from the stored vectors.
- In `probes/explanations/summary.json`, check `mean_faithfulness` and `hallucination_rate` for
  each rater and each match quality, `mentions_gaps_rate` on weak matches, and
  `auto_hallucination_rate` (skills named that appear in neither document).

## Python helpers (`scripts/python/eval_plus/`)

`judge_panel.py`, `compare_runs.py` and `direction_gaps.py` are offline reports.
`judge_probes.py`, `substitution.py`, `explanations.py` and `list_models.py` call Voyager.
`seed_judge_rows.py`, `clone_eval_dir.py` and `same_queries.py` are the offline plumbing that lets
new folders reuse paid labels. `_common.py` holds the shared code. Every module's docstring has
its usage.
