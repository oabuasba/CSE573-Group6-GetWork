# GetWork

GetWork (CSE 573, Group 6) is a two-way resume and job matcher for software engineering and adjacent fields. Given a resume it returns the top-k job postings; given a posting it returns the top-k candidates. It builds a skill taxonomy from the corpus so that related skills (React and Vue) earn partial credit, then explains each match with rules and an optional LLM chat agent. Design: [`docs/proposal.md`](docs/proposal.md).

This branch holds what is needed to replicate the work reported in the paper (`docs/overleaf/conference_101719.tex`): the code, the tests, the structured data, the final build's artifacts, and every evaluation result the paper cites. Planning documents, agent configuration, slide generation, trial runs and the very large embedding files are not included (see "What is not in this branch").

## Status

| Stage | State |
| --- | --- |
| Resume and posting preprocessing (`run_resumes`, `run_postings`) | Built |
| Structurer (LLM extraction via ASU Voyager) | Built |
| Alias table, skill taxonomy, relabeling | Built |
| Document embeddings (`doc-embed`) | Built |
| Retrieval (B1+, B2, Full) | Built |
| Web app (FastAPI backend, React UI, deterministic explainer; try `webapp serve --demo`) | Built |
| LLM explanation agent and chat (needs your own LLM settings; `src/getwork/agent`) | Built |
| Evaluation: preliminary run, design experiments, final comparison, human check | Done (results saved under `eval/`) |

## Requirements and install

- Python >= 3.11 and [uv](https://docs.astral.sh/uv/)
- Node >= 20.11 and npm, only for the web UI
- An ASU Voyager account and API key, only for steps that call the LLM or embedding service (structuring, taxonomy and document embedding, the evaluation judges, the web app chat). You create your own key and keep it in your own `.env` (never commit it). Tests, the demo, preprocessing and the offline recomputation below do not need it.

```
git clone <this repository> && cd CSE573-Group6-GetWork
uv sync
```

`uv sync` installs the dependencies from `pyproject.toml` and the commands `structurer`, `alias-table`, `taxonomy`, `relabel`, `doc-embed`, `retrieve`, `evaluate`, `human-eval`, `embed-preflight`, `skill-difficulty` and `webapp`. The optional extra `uv sync --extra embed` (torch, several GB) is only for local embedding models; see [`src/getwork/embed/README.md`](src/getwork/embed/README.md).

Credentials: copy [`.env.example`](.env.example) to `.env` and fill in the three variables it lists (`VOYAGER_API_KEY`, `VOYAGER_BASE_URL`, `VOYAGER_MODEL`). The example file contains placeholders only.

## Quick start (no keys)

```
uv run pytest                        # offline tests with fake clients and fixtures, about a minute
npm --prefix src/web ci              # once; the UI is built from source
npm --prefix src/web run build
uv run webapp serve --demo           # open http://127.0.0.1:8000 (API docs at /docs)
```

The demo uses six built-in resumes and postings. Without the two npm steps the API still runs but there is no UI page. Without LLM settings the server prints `chat agent disabled: ...` and runs with chat off; match explanations stay rules-based. More options (`--host`, `--port`, `--explainer template|agent`, `--model`, `--agent-model`): [`src/getwork/webapp/README.md`](src/getwork/webapp/README.md), [`src/getwork/agent/README.md`](src/getwork/agent/README.md). Frontend tests: `npm --prefix src/web test`.

Expected test result on this branch: all tests pass. (On `dev` one extra documentation test fails; it reads planning files that are not kept here and was removed with them.)

## Repository layout

```
src/getwork/                Python packages, one README per stage (structure, alias, taxonomy, relabel,
                            docembed, retrieval, evaluation, webapp, agent, difficulty)
src/web/                    React UI (Vite)
src/tests/                  tests (offline; fake LLM and embedding clients)
scripts/bash/               pipeline and evaluation drivers (run_pipeline.sh, run_evaluation_preliminary.sh, ...)
scripts/bash/eval_plus/     design experiments, judge probes, substitution test, explanation evaluation
scripts/python/eval_plus/   Python parts of those experiments (experiment.py, judge_panel.py, substitution.py, ...)
scripts/python/final_run/   pin_queries.py, plan_tree.py, check_final.py, recompute_final.py
data/raw/                   raw dataset folders (README says what to download; large files not included)
data/processed/             cleaned resumes and postings (output of run_resumes, run_postings)
data/structured/            LLM-structured records
data/pipeline_run_v7/       the earlier, smaller tree used by the preliminary run and design experiments
artifacts_final/            the final tree used for the final comparison and the human check
eval/preliminary_results/   preliminary run on the earlier tree
eval/plus/                  design experiments, judge panel, probes, substitution test, explanations
eval/final/                 final comparison on the 60 test queries
eval/human_eval/            blind pairs, both authors' labels, agreement and report
eval/human_eval_key/        answer key and judge labels for the human-check pairs
eval/other/                 small earlier runs whose judge labels the label store reuses
docs/overleaf/              paper source (tex, refs.bib, class file) and the UI screenshots
docs/                       proposal and the end-to-end runbook
```

Data flows left to right: `data/raw` -> `data/processed` (`run_resumes`, `run_postings`) -> `data/structured` (`structurer`) -> pipeline run (`scripts/bash/run_pipeline.sh`) -> `eval/`.

## Re-running the evaluation from the saved artifacts (no API calls)

The final comparison, the human check and the design-experiment tables are computed from saved top-10 lists and saved judge or author labels, so the first two can be recomputed offline.

```
# Final comparison (Table III): recomputes every mean, gap, CI and Holm p from eval/final/topk.json and the
# saved judge labels, and compares them with eval/final/results.json (exit 0 when all means match)
uv run python scripts/python/final_run/recompute_final.py

# readiness check of eval/final (every pooled pair has a label, hashes agree)
uv run python scripts/python/final_run/check_final.py

# human check: agreement and nDCG under each label source. The report reads and writes the folder given
# by --out-dir, so work on a copy; the saved report used the gemma and granite judges only.
cp -r eval/human_eval /tmp/human_eval_copy
uv run human-eval report --out-dir /tmp/human_eval_copy --judges gemma,granite
```

`recompute_final.py` reproduces the saved results exactly: nDCG@10 on the 60 test queries is B1+ 0.676, B2 0.853, Full 0.847 (both directions), with B2 - B1+ = +0.177 (Holm p < 0.001) and Full - B2 = -0.006 (Holm p = 0.54). `human-eval report --judges gemma,granite` regenerates `human_report.md` and `human_agreement.json` with identical content (kappa 0.288 between the authors).

What cannot be recomputed offline: re-ranking from embeddings (the document vectors are large and not in this branch; rebuild them as below) and anything that calls a judge model. The variant trees of the design experiments (B2 in record order, header and summary formats, top-2000 and top-3000 skills, k=30) were not kept either; their leaderboards, top-10 lists and all judge labels are in `eval/plus/experiments/` and `eval/plus/labels/`.

## Regenerating from scratch (needs raw data and Voyager credentials)

```
uv run python -m getwork.preprocess.run_resumes     # --zip PATH --out DIR
uv run python -m getwork.preprocess.run_postings    # --data DIR --out DIR
uv run structurer --source resumes --preflight      # contacts Voyager; see the structure README for the full run
ARTIFACTS_DIR=<new folder> bash scripts/bash/run_pipeline.sh [CONFIG_ID]
```

`run_pipeline.sh` runs every step after structuring (alias table, taxonomy, relabel, document embeddings, retrieval) and stops at the first failure. It reads `data/structured` and `data/processed`, writes only to `ARTIFACTS_DIR`, and defaults `CONFIG_ID` to `kmeans-01` (k=10). The embedding steps and, by default, cluster naming make real Voyager calls. Optional variables (`STRUCTURED_DIR`, `PROCESSED_DIR`, `TOP_N`, `NAME_METHOD`) are documented at the top of the script. The full runbook is [`docs/running-end-to-end.md`](docs/running-end-to-end.md). A Voyager credential file (`.env`, see above) is required for these steps. The judge stages refuse to start unless you set `USER_RUN_JUDGE=1`.

Evaluation stages and label rules: [`eval/README.md`](eval/README.md), [`src/getwork/evaluation/README.md`](src/getwork/evaluation/README.md), [`src/getwork/evaluation/humaneval/README.md`](src/getwork/evaluation/humaneval/README.md), [`eval/plus/README.md`](eval/plus/README.md).

Raw datasets (not included): the LinkedIn Job Postings dataset (Kaggle, arshkon) and the IT resume corpus of Jiechieu and Tsopze. Where to download them and where to place the files is in [`data/raw/README.md`](data/raw/README.md).

## Paper to file map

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

## What is not in this branch

- Document embeddings and the large JSONL copies in `artifacts_final/documents`, `canonical/resumes` and `relabeled/resumes` (about 2.5 GB: the `*_b2.npy` and `*_full.npy` vectors and three JSONL files over 50 MB). The Parquet copies of the documents, canonical and relabeled records are included. Rebuild with `scripts/bash/run_pipeline.sh` (Voyager key needed). Without them `webapp serve --artifacts-dir artifacts_final` cannot start; the demo mode and the offline recomputation above do not need them.
- The embeddings of `data/pipeline_run_v7` and the large raw files (see `data/pipeline_run_v7/README.md` and `data/raw/README.md`).
- The variant trees of the design experiments (`artifacts_trial/`), planning and specification documents, agent configuration, slide generation, draft reports and a superseded Kimi judge run. These stay on the `dev` branch.
- Some module READMEs still cite decision identifiers (ADR-n, CC-n) from the planning documents on `dev`.
