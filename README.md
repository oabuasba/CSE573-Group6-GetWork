# GetWork

GetWork (CSE 573, Group 6) is a two-way resume and job matcher for software engineering and adjacent fields. Given a resume it returns the top-k job postings; given a posting it returns the top-k candidates. It builds a skill taxonomy from the corpus so that related skills (React and Vue) earn partial credit, and explains each match with rules and an optional LLM chat agent. Original project proposal: [`docs/proposal.md`](docs/proposal.md). Paper: `docs/overleaf/conference_101719.tex`.

This branch holds what is needed to replicate the paper: code, tests, the structured data, the final build's artifacts and every evaluation result the paper cites. The document embeddings and the raw datasets are not included (see [What is and is not in this branch](#what-is-and-is-not-in-this-branch)).

## Minimum path to a running system

Pick a track. Run every command from the repository root. Prerequisites are listed [below](#prerequisites).

| Track | Needs a Voyager key | Result |
| --- | --- | --- |
| A | No | The demo web app on six built-in resumes and postings |
| B | No | The paper's numbers recomputed from the saved results |
| C | Yes, for the embedding step | The real web app on the 28,779 resumes and 8,416 postings |

### Track A: demo app, no key, minutes

1. `uv sync`. Installs the dependencies and the commands (`webapp`, `structurer`, `doc-embed`, ...).
2. `uv run pytest`. Expected: `1844 passed`, 0 failed, in about a minute (offline, fake clients).
3. `npm --prefix src/web ci`, then `npm --prefix src/web run build`. Expected: `src/web/dist` is created.
4. `uv run webapp serve --demo`. Expected: `GetWork is serving on http://127.0.0.1:8000` and `Artifacts: demo data`. Open that address (API docs at `/docs`).

Without step 3 the API runs but `/` shows "Frontend not built". With no `.env` the server prints `chat agent disabled: ...` and runs with chat off; match explanations are rules-based and never call a model. `uv run webapp check --demo` prints the health JSON (`"mode": "demo"`) without starting a server.

### Track B: reproduce the paper's numbers, no key

```
uv run python scripts/python/final_run/recompute_final.py
uv run python scripts/python/final_run/check_final.py
COPY=$(mktemp -d)
cp -r eval/human_eval/. "$COPY"
uv run human-eval report --out-dir "$COPY" --judges gemma,granite
```

1. `recompute_final.py` recomputes Table III from `eval/final/topk.json` and the saved judge labels. Expected: nDCG@10 on the 60 test queries is B1+ 0.676, B2 0.853, Full 0.847; B2 minus B1+ = +0.177 (Holm p < 0.001); Full minus B2 = -0.006 (Holm p = 0.54); last line `all means match the saved results.json`, exit 0.
2. `check_final.py` checks that every pooled pair has a label and the hashes agree. Expected: exit 0 and a table with the same three means.
3. `human-eval report` reads and writes its `--out-dir`, so it runs on a copy. Expected: it writes `human_report.md` and `human_agreement.json` identical to the saved ones; author kappa 0.288 (56.5 % agreement, 226 of 400 pairs).

Track B recomputes Table III, the human-check numbers and Table IV offline. It does not recompute the Table II design experiments or the preliminary run: those need judge calls or variant trees that are not shipped (their saved results are under `eval/plus/` and `eval/preliminary_results/`). Re-ranking from embeddings needs the document vectors, which Track C rebuilds.

### Track C: real data and the real app, needs a Voyager key

Most of what the app needs is shipped: processed records, structured records, alias table, skill vectors, taxonomy and cluster names. What is missing is the document embeddings, so `webapp serve --artifacts-dir artifacts_final` fails on the shipped files (first with `documents file not found ... run doc-embed build`, and once that is regenerated, with a missing `*_b2.npy`). Rebuilding the embeddings is the only step that needs a key.

#### C-fast: shipped data plus one embedding step (recommended)

1. `cp .env.example .env` and fill in `VOYAGER_API_KEY` and `VOYAGER_BASE_URL` (see [Prerequisites](#prerequisites)); add `VOYAGER_MODEL` if you will use chat or pasted-text queries. Never commit `.env`.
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
   Searching from the corpus's own example documents needs no further call. Typed form queries with B2 or Full embed the query (1 Voyager embedding request per query), pasted-text queries also call the LLM, and the chat button calls the LLM. The embedding flags must match the stored vectors, or the API returns `embedding_mismatch`.

Step 4 writes `_embed_cache/` folders under `artifacts_final/documents/` (about 1.2 GB). Git ignores them (the `*.npy` pattern matches the chunk files); delete them once the `.npy` files exist to free the disk.

#### C-full: rebuild everything from the raw data

Only needed to regenerate the data itself. The commands write to new folders, so the shipped data stays intact.

1. `cp .env.example .env` and fill in `VOYAGER_API_KEY`, `VOYAGER_BASE_URL` and `VOYAGER_MODEL` (steps 3 and 4 call Voyager). Download the two raw datasets (links in [`data/raw/README.md`](data/raw/README.md)):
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
   It is resumable: rerun the same command after an interruption. Cheaper partial runs: `--limit N` (first N records) or `--sample N --seed 0` (random N); a subset pushed through the later steps was not tested here.

   A fresh resume run can end below 28,842 resumes or abort. The saved run (`data/structured/resumes/resumes_structured_summary.json`) aborted on 25 consecutive record failures: `selected` 28,842, `done_total` 28,779, `failures_total` 63, and those 63 resumes still fail validation. The shipped records are those 28,779 resumes (and 8,416 of the 8,423 postings); C-fast skips this step.
4. Everything after structuring in one script (stops at the first failure; prints `==> command` per step). It needs the `.env` from step 1 and calls Voyager three times over: skill embeddings (`taxonomy embed`), cluster naming (`taxonomy name`) and document embeddings (`doc-embed embed`). `NAME_METHOD=heuristic` avoids the naming calls.
   ```
   mkdir -p artifacts_new
   STRUCTURED_DIR=data/structured_new PROCESSED_DIR=data/processed_new ARTIFACTS_DIR=artifacts_new \
     bash scripts/bash/run_pipeline.sh kmeans-01 2>&1 | tee artifacts_new/pipeline_run.txt
   ```
   With `NAME_METHOD=heuristic` the names are offline member lists and the script adds `--allow-member-names`. LLM naming is a model call, so the names, and with them the Full texts and vectors, will differ from the shipped tree. Do not mix the new `.npy` files with the shipped documents.
5. `uv run webapp serve --artifacts-dir artifacts_new --embed-backend voyager --embed-model qwen3-embedding-8b`.

#### Voyager calls per step

| Step | Command | Voyager calls |
| --- | --- | --- |
| Preprocessing | `run_resumes`, `run_postings` | none |
| Structuring (LLM `qwen38-27b`) | `structurer --source resumes\|postings` | At least 1 call per record, 37,265 records (28,842 resumes, 8,423 postings) per the structurer README; cumulative calls not recorded. Last saved invocations: postings 4,442 calls for 4,400 attempted records; resumes 156 calls for 54 attempted (3 succeeded, 51 failed validation) |
| Alias table, counts, grid, select, build, plot, relabel (lookup only), `doc-embed build`, `retrieve run` | `run_pipeline.sh` | none |
| Skill embeddings (`qwen3-embedding-8b`) | `taxonomy embed` | 1,000 skills, 4 chunks, 32 requests plus 1 probe |
| Cluster naming (LLM `qwen38-27b`) | `taxonomy name` (LLM by default) | The saved log shows 13 naming calls (10 clusters, 3 retries), 1 fit-review judge call and 4 rename calls, plus the overlap-review judge calls, which are not logged. Upper bound 43 (`plan_tree.py structured`) |
| Document embeddings (`qwen3-embedding-8b`) | `doc-embed embed` | 74,390 texts (28,779 resumes and 8,416 postings, each as Full and B2), 292 chunks, 2,326 requests plus 1 probe (batches of 32). Produces the vectors that are not shipped |
| Web app, corpus search | `webapp serve` | none |
| Web app, typed or pasted query, chat | `webapp serve` | Only if used: 1 embedding request per Full or B2 query, LLM calls for pasted text and chat |

Tokens and wall-clock were not recorded for any step. The naming-call counts come from `artifacts_final/pipeline_run.txt`; `artifacts_final/pipeline_run_final.txt` is the final build log.

Which steps need a key. Only structuring, `taxonomy embed`, `taxonomy name`, `doc-embed embed`, the two preflights, and text queries and chat in the web app. Tracks A and B need none. With C-fast the only required call is `doc-embed embed` (2,327 requests); structuring, skill embedding and naming are skipped because their outputs ship.

Models. Structuring and cluster naming used the Voyager LLM `qwen38-27b` (recorded in the structured records and in `cluster_names.csv`). Set `VOYAGER_MODEL` to a model id your key can use; list them with `uv run structurer --source resumes --preflight`. Embeddings use `qwen3-embedding-8b` (fixed in `run_pipeline.sh`; the web app must use the same). Mixing models in one dataset is refused unless `--allow-mixed` is passed.

Judge stages (optional; they re-run the evaluation and are not needed to run the system). They need `USER_RUN_JUDGE=1` and are described in [`eval/README.md`](eval/README.md) and [`src/getwork/evaluation/README.md`](src/getwork/evaluation/README.md); `bash scripts/bash/run_evaluation.sh` refuses to start without it. The saved log of the final comparison (`artifacts_final/logs/eval_final.txt`) records 471 new pairs judged by two models (`gemma4-31b-it`, `granite41-30b`): 942 calls, 0 failed, about 620 s and 363 s per judge; 822 of the 1,293 pooled pairs reused saved labels. Tokens are not recorded.

What was checked here: C-fast step 3 was run on a copy (identical outputs) and the embedding counts were computed offline with `scripts/python/final_run/plan_tree.py embed --tree artifacts_final`. The other Track C steps were not run because they call Voyager or need the raw files or the vectors; the structurer and preprocessing flags were read from the code.

## Prerequisites

| Need | Detail |
| --- | --- |
| Python and uv | Python >= 3.11 and [uv](https://docs.astral.sh/uv/) (`uv sync` installs the rest). Linux or WSL |
| Node and npm | Node >= 20.11 and npm, only for the web UI |
| Disk | Track C adds about 1.2 GB of vectors (74,390 x 4,096 float32), about 1.2 GB of embed cache (deletable once the vectors exist) and about 359 MB of regenerated JSONL. C-full also needs the 493 MB `postings.csv` |
| Raw datasets | Only for C-full (step 1) |
| Voyager key | Only for the Track C steps marked Y. Create it in the ASU Voyager portal (<https://voyager.rc.asu.edu>, ASURITE login, ASU network or VPN) |

`.env` (copy [`.env.example`](.env.example), which holds placeholders only; git ignores `.env`):

| Variable | Meaning |
| --- | --- |
| `VOYAGER_API_KEY` | your Voyager API key |
| `VOYAGER_BASE_URL` | the Voyager endpoint, ending in `/v1` |
| `VOYAGER_MODEL` | the LLM model id, needed only for LLM calls (structuring, cluster naming, the web app's pasted-text queries and chat) |

Embedding needs only `VOYAGER_API_KEY` and `VOYAGER_BASE_URL`, plus the embedding model id given as `--embed-model`; it does not read `VOYAGER_MODEL`. The other variables in `.env.example` are commented out and optional (a local LLM server, a local embedding model; the latter needs `uv sync --extra embed`, several GB).

## What is and is not in this branch

Shipped: all code and tests; `data/processed` and `data/structured` (28,779 resumes and 8,416 postings structured by `qwen38-27b`); `artifacts_final` (alias table, skill vectors, taxonomy with its LLM-written names, Parquet copies of the canonical, relabeled and document records, top-10 retrieval lists); every evaluation result under `eval/`; the paper source.

Not shipped, and why:

- Document embeddings (`*_b2.npy`, `*_full.npy`, about 1.2 GB) and four JSONL files (`canonical/resumes`, `relabeled/resumes`, `documents/resumes`, `documents/postings`): size. The JSONL files are regenerated offline (C-fast step 3); the vectors need Voyager (C-fast step 4).
- The raw datasets (large; C-full downloads them).
- Variant trees of the design experiments; their leaderboards, top-10 lists and judge labels are in `eval/plus/`.

## Reference

Detail per stage: the end-to-end runbook [`docs/running-end-to-end.md`](docs/running-end-to-end.md) and the module READMEs [`structure`](src/getwork/structure/README.md), [`alias`](src/getwork/alias/README.md), [`taxonomy`](src/getwork/taxonomy/README.md), [`relabel`](src/getwork/relabel/README.md), [`embed`](src/getwork/embed/README.md), [`docembed`](src/getwork/docembed/README.md), [`retrieval`](src/getwork/retrieval/README.md), [`webapp`](src/getwork/webapp/README.md), [`agent`](src/getwork/agent/README.md), [`difficulty`](src/getwork/difficulty/README.md), [`evaluation`](src/getwork/evaluation/README.md), [`humaneval`](src/getwork/evaluation/humaneval/README.md), [`eval/plus`](eval/plus/README.md).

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
scripts/python/human_eval/  judge_table.py
scripts/python/other/       peek_dev_metrics.py (read-only look at development-split judge metrics)
data/raw/                   raw dataset folders (large files not included)
data/processed/             cleaned resumes and postings
data/structured/            LLM-structured records
data/pipeline_run_v7/       earlier, smaller tree used by the preliminary run and design experiments; not needed to run the system
artifacts_final/            the final tree (final comparison and human check)
eval/preliminary_results/   preliminary run on the earlier tree
eval/plus/                  design experiments, judge panel, probes, substitution test, explanations
eval/final/                 final comparison on the 60 test queries
eval/human_eval/            blind pairs, both authors' labels, agreement and report
eval/human_eval_key/        answer key and judge labels for the human-check pairs
eval/README.md              what each evaluation folder holds
eval/other/                 small earlier runs whose judge labels the judge stages reuse; not needed to run the system
docs/proposal.md            original project proposal
docs/running-end-to-end.md  step-by-step runbook
docs/overleaf/              paper source and the UI screenshots
```

Data flow: `data/raw` -> `data/processed` (`run_resumes`, `run_postings`) -> `data/structured` (`structurer`) -> `scripts/bash/run_pipeline.sh` -> `webapp serve` and `eval/`.
