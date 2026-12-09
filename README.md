# GetWork

GetWork (CSE 573, Group 6) is a two-way resume and job matcher for software engineering and adjacent fields. Given a resume it returns the top-k job postings; given a posting it returns the top-k candidates. It builds a skill taxonomy from the corpus so that related skills (React and Vue) earn partial credit, and explains each match with rules and an optional LLM chat agent. Design: [`docs/proposal.md`](docs/proposal.md). Paper: `docs/overleaf/conference_101719.tex`.

This branch holds what is needed to replicate the paper: code, tests, the structured data, the final build's artifacts and every evaluation result the paper cites. Not included: planning documents, trial runs and the document embeddings (see [What is and is not in this branch](#what-is-and-is-not-in-this-branch)).

## Minimum path to a running system

Pick a track. Run every command from the repository root. Prerequisites are listed [below](#prerequisites).

| Track | Needs a Voyager key | Result |
| --- | --- | --- |
| A | No | The demo web app on six built-in resumes and postings |
| B | No | The paper's numbers recomputed from the saved results |
| C | Yes, for the embedding step | The real web app on the 28,779 resumes and 8,416 postings |

### Track A: demo app, no key, minutes

1. `uv sync`. Installs the dependencies and the commands (`webapp`, `structurer`, `doc-embed`, ...).
2. `uv run pytest`. Expected: `1844 passed` in about a minute (offline, fake clients).
3. `npm --prefix src/web ci`, then `npm --prefix src/web run build`. Expected: `src/web/dist` is created.
4. `uv run webapp serve --demo`. Expected: `GetWork is serving on http://127.0.0.1:8000` and `Artifacts: demo data`. Open that address (API docs at `/docs`).

Without step 3 the API runs but `/` shows "Frontend not built". With no `.env` the server prints `chat agent disabled: ...` and runs with chat off; match explanations are rules-based and never call a model. `uv run webapp check --demo` prints the health JSON (`"mode": "demo"`) without starting a server.

### Track B: reproduce the paper's numbers, no key

```
uv run python scripts/python/final_run/recompute_final.py
uv run python scripts/python/final_run/check_final.py
cp -r eval/human_eval /tmp/human_eval_copy
uv run human-eval report --out-dir /tmp/human_eval_copy --judges gemma,granite
```

1. `recompute_final.py` recomputes Table III from `eval/final/topk.json` and the saved judge labels. Expected: nDCG@10 on the 60 test queries is B1+ 0.676, B2 0.853, Full 0.847; B2 minus B1+ = +0.177 (Holm p < 0.001); Full minus B2 = -0.006 (Holm p = 0.54); last line `all means match the saved results.json`, exit 0.
2. `check_final.py` checks that every pooled pair has a label and the hashes agree. Expected: exit 0 and a table with the same three means.
3. `human-eval report` reads and writes its `--out-dir`, so it runs on a copy. Expected: it writes `human_report.md` and `human_agreement.json` identical to the saved ones; author kappa 0.288 (56.5 % agreement, 226 of 400 pairs).

Re-ranking from embeddings and anything that calls a judge model cannot be recomputed offline: the document vectors are not in this branch (Track C rebuilds them).

### Track C: real data and the real app, needs a Voyager key

Most of what the app needs is shipped: processed records, structured records, alias table, skill vectors, taxonomy and cluster names. What is missing is the document embeddings, so `webapp serve --artifacts-dir artifacts_final` fails on the shipped files (first with `documents file not found ... run doc-embed build`, and once that is regenerated, with a missing `*_b2.npy`). Rebuilding the embeddings is the only step that needs a key.

#### C-fast: shipped data plus one embedding step (recommended)

1. `cp .env.example .env` and fill in the three `VOYAGER_*` variables (see [Prerequisites](#prerequisites)). Never commit `.env`.
2. Optional check, 2 embedding requests: `uv run embed-preflight --embed-backend voyager --embed-model qwen3-embedding-8b`. Expected: JSON with `norms_ok` true.
3. Regenerate the JSONL files that are not shipped (offline, no key). On a copy they reproduced the shipped Parquet files and document summaries byte for byte:
   ```
   uv run alias-table apply --structured-dir data/structured --artifacts-dir artifacts_final
   uv run relabel --artifacts-dir artifacts_final --processed-dir data/processed
   uv run doc-embed build --artifacts-dir artifacts_final --processed-dir data/processed --b2-order record --full-format summary
   ```
   The two flags on the last line are the final design (the same as `run_pipeline.sh`). The command's own defaults (`grouped`, `headers`) are the earlier design and give different texts.
4. Embed the documents (Voyager, 74,390 texts; see the table below). Expected: progress lines per 10 % of chunks, then one JSON report per source with `"dim": 4096`; `*_full.npy` and `*_b2.npy` appear under `artifacts_final/documents/`. After an interruption rerun the same command; finished chunks are cached.
   ```
   uv run doc-embed embed --artifacts-dir artifacts_final --embed-backend voyager --embed-model qwen3-embedding-8b
   ```
5. `uv run webapp check --artifacts-dir artifacts_final`. Expected: exit 0, `"mode": "artifacts"`, 28,779 resumes and 8,416 postings, systems B1+, B2, Full.
6. Serve it:
   ```
   uv run webapp serve --artifacts-dir artifacts_final --embed-backend voyager --embed-model qwen3-embedding-8b
   ```
   Searching from the corpus's own example documents needs no further call. Typed form queries with B2 or Full embed the query (1 Voyager embedding request per query), pasted-text queries also call the LLM, and the chat button calls the LLM. The embedding flags must match the stored vectors, or the API returns `embedding_mismatch`. Calls per query and per chat turn are not recorded.

Step 4 writes `_embed_cache/` folders under `artifacts_final/documents/` (about 1.2 GB) that git does not ignore; delete them once the `.npy` files exist.

What was checked here: step 3 was run on a copy (identical outputs) and the embedding counts were computed offline with `scripts/python/final_run/plan_tree.py embed --tree artifacts_final`. Steps 1, 2, 4 to 6 were not run because they call Voyager or need the vectors.

Smaller alternative: `data/pipeline_run_v7` (the preliminary tree, 10,567 resumes and 8,416 postings, earlier text design) ships its document records and lacks only the four `.npy` files. `uv run doc-embed embed --artifacts-dir data/pipeline_run_v7 --embed-backend voyager --embed-model qwen3-embedding-8b` embeds 37,966 texts in 1,188 requests; then serve it with `--artifacts-dir data/pipeline_run_v7`. It is not the tree behind the paper's final numbers.

#### C-full: rebuild everything from the raw data

Only needed to regenerate the data itself. The commands write to new folders, so the shipped data stays intact.

1. Download the two raw datasets (links in [`data/raw/README.md`](data/raw/README.md)):
   - Kaggle "LinkedIn Job Postings (2023-2024)" (arshkon): place `postings.csv` (493 MB) at `data/raw/job_postings/companies/postings.csv`. The small CSVs next to it are already in the branch.
   - Jiechieu and Tsopze IT resume corpus (<https://github.com/florex/resume_corpus>): place `resumes_corpus.zip` (85 MB) at `data/raw/resume_corpus/resumes_corpus.zip`.
2. Preprocess (offline):
   ```
   uv run python -m getwork.preprocess.run_resumes --out data/processed_new/resumes
   uv run python -m getwork.preprocess.run_postings --out data/processed_new/postings
   ```
3. Structure with the LLM (Voyager). First `uv run structurer --source resumes --preflight` (1 model-info request; expect `found: true`) and `--dry-run` (no calls). Then, per source:
   ```
   uv run structurer --source resumes --in-dir data/processed_new/resumes --out-dir data/structured_new/resumes
   uv run structurer --source postings --in-dir data/processed_new/postings --out-dir data/structured_new/postings
   ```
   It is resumable: rerun the same command after an interruption. Cheaper partial runs: `--limit N` (first N records) or `--sample N --seed 0` (random N). A subset pushed through the later steps was not tested here; the shipped `data/pipeline_run_v7` was built on 10,567 of the resumes, so partial structuring was used before.
4. Everything after structuring in one script (stops at the first failure; prints `==> command` per step):
   ```
   mkdir -p artifacts_new
   STRUCTURED_DIR=data/structured_new PROCESSED_DIR=data/processed_new ARTIFACTS_DIR=artifacts_new \
     bash scripts/bash/run_pipeline.sh kmeans-01 2>&1 | tee artifacts_new/pipeline_run.txt
   ```
   `NAME_METHOD=heuristic` skips the LLM naming calls (offline member-list names; the script then adds `--allow-member-names`). Cluster naming is an LLM call, so the names, and with them the Full texts and vectors, will differ from the shipped tree. Do not mix the new `.npy` files with the shipped documents.
5. `uv run webapp serve --artifacts-dir artifacts_new --embed-backend voyager --embed-model qwen3-embedding-8b`.

Steps 2 to 5 were not run here (they need the raw files or the key); the structurer and preprocessing flags were read from the code.

#### Voyager calls per step

| Step | Command | Voyager calls | Approx. tokens | Wall clock |
| --- | --- | --- | --- | --- |
| Raw download, preprocessing | `run_resumes`, `run_postings` | N | none | not recorded |
| Structuring (LLM `qwen38-27b`) | `structurer --source resumes\|postings` | Y: at least 1 call per record, 37,265 records (28,842 resumes, 8,423 postings) per the structurer README. Cumulative calls not recorded. Last saved invocations: postings 4,442 calls for 4,400 attempted records; resumes 156 calls for 54 attempted (3 succeeded, 51 failed validation; 63 resumes remain failed) | not recorded (the README's estimate of about 2.5k in and 0.6k out per record is an inference for a local GPU) | not recorded; the README expects "a day or more" |
| Alias table, counts, grid, select, build, plot, relabel (lookup only), `doc-embed build`, `retrieve run` | `run_pipeline.sh` | N | none | not recorded |
| Skill embeddings (`qwen3-embedding-8b`) | `taxonomy embed` | Y: 1,000 skills, 4 chunks, 32 requests plus 1 probe | not recorded | not recorded |
| Cluster naming (LLM `qwen38-27b`) | `taxonomy name` (LLM by default) | Y: the saved log shows 13 naming calls (10 clusters, 3 retries), 1 fit-review judge call and 4 rename calls, plus the overlap-review judge call(s), which are not logged. Upper bound 43 (`plan_tree.py structured`) | not recorded | not recorded |
| Document embeddings (`qwen3-embedding-8b`) | `doc-embed embed` | Y: 74,390 texts (28,779 resumes and 8,416 postings, each as Full and B2), 292 chunks, 2,326 requests plus 1 probe (batches of 32). Produces the vectors that are not shipped | not recorded; the texts total 39.3 million characters (measured from the document tables) | not recorded; file times show both sources finished within about 1.6 h of the documents being built |
| Web app, corpus search | `webapp serve` | N | none | |
| Web app, typed or pasted query, chat | `webapp serve` | Y, only if used: 1 embedding request per Full or B2 query, LLM calls for pasted text and chat | not recorded | |

Which steps need a key. Only structuring, `taxonomy embed`, `taxonomy name`, `doc-embed embed`, the two preflights, and text queries and chat in the web app. Tracks A and B need none. With C-fast the only required call is `doc-embed embed` (2,327 requests); structuring, skill embedding and naming are skipped because their outputs ship. The structured data is large (37,265 records, one LLM call each at minimum), which is why C-fast reuses it.

Models. Structuring and cluster naming used the Voyager LLM `qwen38-27b` (recorded in the structured records and in `cluster_names.csv`). Set `VOYAGER_MODEL` to a model id your key can use; list them with `uv run structurer --source resumes --preflight`. Embeddings use `qwen3-embedding-8b` (fixed in `run_pipeline.sh`; the web app must use the same). Mixing models in one dataset is refused unless `--allow-mixed` is passed.

Judge stages (optional; they re-run the evaluation and are not needed to run the system). They need `USER_RUN_JUDGE=1` and are described in [`eval/README.md`](eval/README.md) and [`src/getwork/evaluation/README.md`](src/getwork/evaluation/README.md); `bash scripts/bash/run_evaluation.sh` refuses to start without it. The saved log of the final comparison (`artifacts_final/logs/eval_final.txt`) records 471 new pairs judged by two models (`gemma4-31b-it`, `granite41-30b`): 942 calls, 0 failed, about 620 s and 363 s per judge; 822 of the 1,293 pooled pairs reused saved labels. Tokens are not recorded.

## Prerequisites

| Need | Detail |
| --- | --- |
| Python and uv | Python >= 3.11 and [uv](https://docs.astral.sh/uv/) (`uv sync` installs the rest). Linux or WSL |
| Node and npm | Node >= 20.11 and npm, only for the web UI |
| Disk | Track C adds about 1.2 GB of vectors (74,390 x 4,096 float32), about 1.2 GB of embed cache and about 0.4 GB of regenerated JSONL. C-full also needs the 493 MB `postings.csv` |
| Raw datasets | Only for C-full (step 1) |
| Voyager key | Only for the Track C steps marked Y. Create it in the ASU Voyager portal (<https://voyager.rc.asu.edu>, ASURITE login, ASU network or VPN) |

`.env` (copy [`.env.example`](.env.example), which holds placeholders only; git ignores `.env`):

| Variable | Meaning |
| --- | --- |
| `VOYAGER_API_KEY` | your Voyager API key |
| `VOYAGER_BASE_URL` | the Voyager endpoint, ending in `/v1` |
| `VOYAGER_MODEL` | the LLM model id, used by structuring, naming and the web app's text queries and chat |

The other variables in `.env.example` are commented out and optional (a local LLM server, a local embedding model; the latter needs `uv sync --extra embed`, several GB).

## What is and is not in this branch

Shipped: all code and tests; `data/processed` and `data/structured` (28,779 resumes and 8,416 postings structured by `qwen38-27b`); `artifacts_final` (alias table, skill vectors, taxonomy with its LLM-written names, Parquet copies of the canonical, relabeled and document records, top-10 retrieval lists); `data/pipeline_run_v7`; every evaluation result under `eval/`; the paper source.

Not shipped, and why:

- Document embeddings (`*_b2.npy`, `*_full.npy`, about 1.2 GB) and four JSONL files (`canonical/resumes`, `relabeled/resumes`, `documents/resumes`, `documents/postings`): size. The JSONL files are regenerated offline (C-fast step 3); the vectors need Voyager (C-fast step 4).
- The raw datasets and the embeddings of `data/pipeline_run_v7` (see [`data/pipeline_run_v7/README.md`](data/pipeline_run_v7/README.md)).
- Variant trees of the design experiments (their leaderboards, top-10 lists and judge labels are in `eval/plus/`), planning documents, agent configuration, slide generation, draft reports and a superseded Kimi judge run. These stay on `dev`.
- Some module READMEs still cite decision identifiers (ADR-n, CC-n) from the planning documents on `dev`. On `dev` one extra documentation test fails; it reads planning files that are not kept here.

## Reference

Detail per stage: the end-to-end runbook [`docs/running-end-to-end.md`](docs/running-end-to-end.md) and the module READMEs [`structure`](src/getwork/structure/README.md), [`alias`](src/getwork/alias/README.md), [`taxonomy`](src/getwork/taxonomy/README.md), [`relabel`](src/getwork/relabel/README.md), [`embed`](src/getwork/embed/README.md), [`docembed`](src/getwork/docembed/README.md), [`retrieval`](src/getwork/retrieval/README.md), [`webapp`](src/getwork/webapp/README.md), [`agent`](src/getwork/agent/README.md), [`difficulty`](src/getwork/difficulty/README.md), [`evaluation`](src/getwork/evaluation/README.md), [`humaneval`](src/getwork/evaluation/humaneval/README.md), [`eval/plus`](eval/plus/README.md).

### Status

| Stage | State |
| --- | --- |
| Preprocessing, structurer (Voyager), alias table, taxonomy, relabeling | Built |
| Document embeddings, retrieval (B1+, B2, Full) | Built |
| Web app (FastAPI, React UI, rules-based explainer) and LLM chat agent | Built |
| Evaluation: preliminary run, design experiments, final comparison, human check | Done, results under `eval/` |

### Repository layout

```
src/getwork/                Python packages, one README per stage
src/web/                    React UI (Vite)
src/tests/                  tests (offline; fake LLM and embedding clients)
scripts/bash/               run_pipeline.sh, run_evaluation.sh, run_evaluation_preliminary.sh, match_random.sh
scripts/bash/eval_plus/     design experiments, judge probes, substitution test, explanation evaluation
scripts/bash/human_eval/    judging of the human-check pairs
scripts/python/eval_plus/   Python parts of those experiments
scripts/python/final_run/   pin_queries.py, plan_tree.py, check_final.py, recompute_final.py
data/raw/                   raw dataset folders (large files not included)
data/processed/             cleaned resumes and postings
data/structured/            LLM-structured records
data/pipeline_run_v7/       the earlier, smaller tree (preliminary run and design experiments)
artifacts_final/            the final tree (final comparison and human check)
eval/preliminary_results/   preliminary run on the earlier tree
eval/plus/                  design experiments, judge panel, probes, substitution test, explanations
eval/final/                 final comparison on the 60 test queries
eval/human_eval/            blind pairs, both authors' labels, agreement and report
eval/human_eval_key/        answer key and judge labels for the human-check pairs
eval/other/                 small earlier runs whose judge labels the label store reuses
docs/overleaf/              paper source and the UI screenshots
```

Data flow: `data/raw` -> `data/processed` (`run_resumes`, `run_postings`) -> `data/structured` (`structurer`) -> `scripts/bash/run_pipeline.sh` -> `webapp serve` and `eval/`.

### Paper to file map

| Paper item | Produced by or stored in |
| --- | --- |
| Table I, dataset counts (raw, IT domain, quality filters, deduplication, structured 28,779 resumes and 8,416 postings) | `data/processed/*/*_summary.json`, `data/structured/*/*_structured_summary.json`, `artifacts_final/canonical/*/*_summary.json` |
| Taxonomy: 1,000 skills, grid of 29 clusterings, k-means k=10 (silhouette 0.074), DBSCAN alternative, cluster names | `artifacts_final/taxonomy/` (`grid_results.csv`, `selection.json`, `taxonomy.json`, `cluster_names.csv`, `plots/`) |
| Share of skill mentions under Other (34.9 % resumes, 48.6 % postings) | `artifacts_final/pipeline_run_final.txt` (`other_share`) |
| Skill difficulty | `artifacts_final/difficulty/` |
| Test queries and pooling (60 test queries, 1,293 pairs) | `eval/final/sets.json`, `pool_postings.json`, `topk.json`; pinned by `scripts/python/final_run/pin_queries.py` |
| Judge pair choice: probes, rubric variants v3 and v4, five-judge panel, kappa | `eval/plus/reports/{judge_panel,probes,rubric_judge_v3,rubric_judge_v4}.md`, `eval/plus/probes/{judge,model_*}`, `eval/plus/labels/judges/` |
| Preliminary run (kappa 0.547; B2 over B1+ by 0.117 and 0.195; Full 0.037 and 0.036 below B2) | `eval/preliminary_results/report.md`, `metrics.json`, `agreement.json` |
| Substitution test (share kept 0.055 vs 0.004; Full summary +0.032, p = 0.001) | `eval/plus/probes/substitution/<tree>/summary.json`, `eval/plus/README.md` section 4 |
| Table II, design variants against B2 (text format, taxonomy size, score fusion) | `eval/plus/experiments/variants/` and `fusion/` (`leaderboard.md`, `results.json`); job files in `scripts/python/eval_plus/jobs/`; B1+ weights in `experiments/b1plus_weights/` |
| Confirmation check (-0.010, Holm p = 0.23) | `eval/plus/experiments/confirm_test/` |
| Table III, final comparison on the 60 test queries | `eval/final/leaderboard.md`, `eval/final/results.json`; recompute with `recompute_final.py` |
| Human check: agreement (226 of 400, kappa 0.288, weighted 0.446), judge-author kappa, final-label kappa | `eval/human_eval/human_report.md`, `human_agreement.json`; labels in `eval/human_eval/human/{omar,prathyush}.jsonl`; key and judge labels in `eval/human_eval_key/` |
| Table IV, nDCG@10 under each label source on the human set | `eval/human_eval/human_report.md` (Ranking metrics) |
| Explanation faithfulness | `eval/plus/probes/explanations/` |
| UI screenshots (home, input, understood record, rank 1, dot plot, chat) | `docs/overleaf/figures/`, taken from `webapp serve`; the pipeline figure is TikZ in the paper source |
