# human-eval: the two-author labeling runbook

`human-eval` has three commands. `select` picks 400 resume-posting pairs (whole test queries) from
the final-run folder and writes a blind folder plus an answer key. `label` is a terminal labeler
that each of the two authors runs. `report` compares the authors with each other, with the LLM
judges and across the three final systems. Everything here is offline except the judge calls in
"Judge calls", which only the user runs.

## Quick start

Needs Linux, macOS or WSL (the labeler uses a raw terminal). After `uv sync --offline`:

```
uv run --offline human-eval select                    # one author, once; --dry-run only prints the plan
uv run --offline human-eval label --author omar       # each author, with their own slug
uv run --offline human-eval report                    # after both authors finish
```

If the script is not installed, use `uv run python -m getwork.evaluation.humaneval.cli select` (the
same for `label` and `report`).

Default paths: blind folder `eval/human_eval`, answer key `eval/human_eval_key/human_key.json`,
texts from `data/processed`, final-run folder `eval/final`, judge files under
`eval/human_eval_key/judge_run`. Labeler keys: `0`, `1`, `2` give the label and move on; `s` skips
the pair (it comes back at the end); `u` goes back one pair; `?` shows the rubric; `j`/`k`, the
arrow keys, space, page up/down, `g`/`G` scroll; `r` and `p` jump to the resume and the posting;
`q` or Ctrl-C quits. Every label is saved and flushed at once, so any stop point is safe.

Who runs what: one author runs `select` and pushes `eval/human_eval/`; both pull it. Each author
labels in their own checkout and commits only their own `eval/human_eval/human/<author>.jsonl`
and its sidecar `<author>.skipped.json`.

The target is 400 pairs per author, the same 400 for both: whole queries, 19 or so on the
confirmation pool (`select --dry-run` prints the real count of queries and pairs). A
query-complete set is what lets the report compute nDCG, Kendall tau and the system gaps under
human labels; a partial query cannot be ranked.

`select` reads the folder written by final-run: `--final-dir eval/final`, to be used only after
`final_run.sh check` exits 0. To point it at the confirmation run instead:

```
uv run --offline human-eval select --final-dir eval/plus/experiments/confirm_test \
  --base-dir eval/preliminary_results --system-map "B2=B2 record,Full=Chosen"
```

## Pilot first

The pilot is the first 2 queries (47 pairs at the default seed on the confirmation pool; `select`
prints the actual size) of the same 400. Nothing is a separate sample.

1. Each author runs `label --author NAME --pilot`.
2. `label --author NAME --status` prints the timing per pair and the projected hours. The budget
   of 7 hours is 1.05 minutes per pair; the resume of a query is read once for its roughly 21 pairs.
3. Check that the screens are readable: wrapping, scrolling, the rubric overlay on `?`, and the
   ETA after ten labels.
4. `report --pilot` shows author-author agreement and kappa only. It shows no judge data on
   purpose. A slice of 47 pairs has a kappa interval of about +/-0.2, so only a gross problem
   (kappa under 0.3, or one author using a single label) is a reason to agree on how to read the
   rubric. It is never a reason to change the labels already given.
5. Run `label` without `--pilot` to continue: nothing is relabeled or discarded and no file is
   edited. `--pilot` and `--limit N` only limit what the session shows (`--limit N` also prints
   the line "pilot slice complete" when N reaches the end of the pilot slice, which is harmless).

## Judge calls

The LLM judges label the chosen pairs. About 100 new pairs per model are needed for llama, kimi
and mimo on the confirmation pool (`select --dry-run` prints the real numbers); gemma and granite
need none. These commands make real Voyager calls and are run by the user only; no agent runs
them:

```
bash scripts/bash/human_eval/judge_human_pairs.sh plan                      # offline
USER_RUN_JUDGE=1 ENV_FILE=.env bash scripts/bash/human_eval/judge_human_pairs.sh submit
USER_RUN_JUDGE=1 ENV_FILE=.env bash scripts/bash/human_eval/judge_human_pairs.sh status
USER_RUN_JUDGE=1 ENV_FILE=.env bash scripts/bash/human_eval/judge_human_pairs.sh collect
```

The files land in `eval/human_eval_key/judge_run/<name>/judges/judge-a.jsonl` and `report` reads
them together with the existing judge files. Notes: `select` records `max_chars` in
`judge_job.json`, but the wrapper and `batch_tasks.py submit-pairs` use their own default of
20000, so keep `select --max-chars` at its default 20000. `status` and `collect` act on every
job and ignore a NAME argument.

## Stopping early

Any stop point leaves whole queries complete up to it. `report --allow-partial` uses the pairs
both authors labeled for agreement and only the queries complete for both for the ranking
metrics, and says how many that is. The authors should stop at the same query. Without
`--allow-partial` the report refuses and says how many pairs are missing.

## Blindness rules

- Never open `eval/human_eval_key/`, `eval/plus/` or `eval/preliminary_results/judges` while
  labeling.
- Do not discuss labels until both authors have finished.
- Apply the seniority cap of the rubric yourself.
- Do not run the final report before both finish. The pilot report is the only exception.
- Commit only your own `human/<author>.jsonl` and sidecar; commit the key folder after both finish.

## Reading the report

`report` writes `human_agreement.json` and `human_report.md` in `eval/human_eval`. It prints the D-13
decision (`judges_reliable`, `revise_once`, `subjective` or `undetermined`) and, per rule,
the kappa of the member judges against the authors, including the gemma + granite and the
gemma + kimi what-if. The ranking tables (nDCG@10, tau and the gaps B2-B1+, Full-B2, Full-B1+)
have wide intervals, because there are only about ten queries per direction; read them as
descriptive. The pool for nDCG is the three final systems, so it differs from the five-system
leaderboard. Notes at the end name an underpowered set, partly labeled sets and incomplete
queries. `report --pilot` prints raw agreement and kappa values and writes `human_pilot_report.md`.
