# Skill difficulty runbook

The candidates dot plot groups a posting's skills by difficulty (Easy, Medium, Hard, Unrated).
The levels come from this offline step: the `skill-difficulty` command rates every skill in the
tree's taxonomy (the top 1,000 skills) as `easy`, `medium` or `hard` with a language model, one
call per cluster (ADR-43, CC-22). Difficulty is presentation only. It never feeds rankings,
scores, documents, the agent or the evaluation.

Difficulty means the typical time an IT professional needs to reach working proficiency in the
skill: easy is under about 1 month, medium is about 1 to 6 months, and hard is more than about
6 months. The prompt is `prompts/difficulty_v1.md`. Each skill is rated next to the other skills
of its cluster, so levels are most comparable within a cluster. The ratings file carries this
caveat as `scope_note`, and the plot shows it under the table.

## Commands

```
uv run skill-difficulty plan   [--artifacts-dir DIR] [--max-batch 200] [--model M]
USER_RUN_VOYAGER=1 uv run skill-difficulty rate [--artifacts-dir DIR] [--max-batch 200]
                               [--max-tokens 8192] [--reasoning-effort none|low|medium|high|omit]
                               [--force] [--backend B] [--model M] [--env-file F] [--extra-body JSON]
uv run skill-difficulty export [--artifacts-dir DIR] [--per-cluster 5] [--seed 0] [--force]
```

`--artifacts-dir` must be the run folder itself, for example `artifacts_trial/v6`. It must hold
`taxonomy/taxonomy.json`.

- `skill-difficulty plan` reads only the taxonomy. It makes no client, reads no `.env` and writes
  nothing. It prints the plan as JSON on stdout: the batches, `calls` (one per batch),
  `max_calls` (calls x 3 with validation retries) and `output_exists`. It also prints one summary
  line on stderr.
- `skill-difficulty rate` makes real model calls. It refuses (exit 2) unless the environment has
  `USER_RUN_VOYAGER=1`, and only the user runs it. There is one call per cluster at temperature 0.
  Clusters over `--max-batch` skills are cut into parts. A reply must rate every listed skill
  exactly once. A rejected reply is retried with feedback, at most 3 calls per batch. After that
  the batch is recorded as failed and its skills stay unrated. The command refuses to replace an
  existing ratings file unless `--force` is given.
- `skill-difficulty export` writes the ratings CSV and the spot-check sample. It never replaces
  an existing `spotcheck.csv`, which may hold your answers, unless `--force` is given.

## Run order

1. Plan (offline): `uv run skill-difficulty plan --artifacts-dir artifacts_trial/v6`. Check the
   call count (10 on the k=10 trees) and that `output_exists` is false.
2. Rate (user-run, real calls):
   `USER_RUN_VOYAGER=1 uv run skill-difficulty rate --artifacts-dir artifacts_trial/v6 --model <model id>`.
   The log is `artifacts_trial/v6/difficulty/rate_<UTC>.log`. Exit 1 means some batches failed.
   Rerun with `--force` (about 10 calls).
3. Export and spot-check: `uv run skill-difficulty export --artifacts-dir artifacts_trial/v6`,
   then follow the spot-check procedure below.
4. Serve: `uv run webapp serve --artifacts-dir artifacts_trial/v6` prints
   `Difficulty ratings: ...`. A missing or stale file prints a `note:` line instead, and every
   column shows as Unrated.

## Spot-check before use

`difficulty/spotcheck.csv` holds a seeded sample of up to 5 rated skills per cluster (50 rows on
a 10-cluster tree). The same `--seed` always gives the same rows. The columns are `cluster_id,
cluster, skill, difficulty, agree_author_1, agree_author_2, note`.

1. Each author fills their own column (`agree_author_1` or `agree_author_2`) with `y` or `n` for
   every row, independently, and may add a `note`.
2. **The 80% rule:** use the ratings in the UI screenshot and the report only if both authors
   mark at least 80% of the rows `y`. Otherwise, revise the rubric as `difficulty_v2` and rerun
   the rating.
3. The report states the agreement share.

The check is manual. No code enforces it.

## Files written

All files go under `<tree>/difficulty/`:

| File | Written by | Notes |
|---|---|---|
| `skill_difficulty.json` | `rate` | Format `skill_difficulty_v1`. It is content-versioned and stamped with the taxonomy version. There is one rating per taxonomy skill, and `difficulty` is null when the skill's batch failed. |
| `rate_<YYYYMMDDTHHMMSSZ>.log` | `rate` | A new file every run (`_2`, `_3`, ... on a name clash), never overwritten. The first line is the plan, written before the first call. Secrets are redacted. |
| `skill_difficulty.csv` | `export` | Every rating, in file order. |
| `spotcheck.csv` | `export` | The seeded sample with empty answer columns. |

The web app reads `skill_difficulty.json` only when its taxonomy version matches the served tree.
A rebuilt taxonomy makes the file stale until you rerun `rate`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | ok |
| 1 | `rate` finished with failed batches; the file is still written and their skills are unrated |
| 2 | usage, gate (`USER_RUN_VOYAGER` not set), config or input error, or an existing output without `--force`; `error: ...` on stderr |
| 3 | fatal model error (401, 403, 404, 410); `fatal:` in the log and no ratings file |
