"""Do the system gaps differ between resume->posting and posting->resume? (offline)

For each gap (Full-B2, B2-B1+, Full-B1+) and metric, the per-query gap is computed in each
direction from the run's judge labels; the two directions use different query sets, so their
difference gets an unpaired bootstrap interval and a permutation p value. With 30 queries per
direction the intervals are wide: read the result as descriptive.

  uv run python scripts/python/eval_plus/direction_gaps.py --dir eval/preliminary_results
"""

from __future__ import annotations

import argparse
from pathlib import Path

import _common as c

METRICS = ("nDCG@10", "P@10", "MRR", "P@5")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--n-resamples", type=int, default=5000)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    run = c.EvalRun.load(args.dir)
    labels = c.labels_table(args.dir)
    per_dir = {}
    for direction in c.DIRECTIONS:
        scores, missing = c.per_query(run.top(direction), labels, run.queries[direction])
        if missing:
            print(f"note: {direction} has {missing} unlabeled pooled pairs (counted as 0)")
        per_dir[direction] = (scores, [q for q in run.queries[direction] if q in scores["Full"]])
    out = {}
    print(f"# Direction comparison ({args.dir})\n")
    print("| Gap | Metric | resume->posting | posting->resume | Difference | 95% CI | p |")
    print("|---|---|---|---|---|---|---|")
    for a, b in c.GAPS:
        for metric in METRICS:
            vecs = {}
            for direction, (scores, queries) in per_dir.items():
                vecs[direction] = c.vector(scores[a], metric, queries) - c.vector(scores[b], metric, queries)
            res = c.unpaired_diff(vecs["resume_to_posting"], vecs["posting_to_resume"], n=args.n_resamples)
            out[f"{a}-{b}:{metric}"] = {**res, "resume_to_posting": float(vecs["resume_to_posting"].mean()),
                                        "posting_to_resume": float(vecs["posting_to_resume"].mean())}
            print(f"| {a}-{b} | {metric} | {c.fmt(vecs['resume_to_posting'].mean())} | "
                  f"{c.fmt(vecs['posting_to_resume'].mean())} | {c.fmt(res['diff'])} | "
                  f"[{c.fmt(res['ci'][0])}, {c.fmt(res['ci'][1])}] | {c.fmt_p(res['p'])} |")
    print("\n| System | Metric | resume->posting | posting->resume |\n|---|---|---|---|")
    for s in c.SYSTEMS:
        for metric in ("nDCG@10", "P@10"):
            vals = [c.vector(per_dir[d][0][s], metric, per_dir[d][1]).mean() for d in c.DIRECTIONS]
            print(f"| {s} | {metric} | {c.fmt(vals[0])} | {c.fmt(vals[1])} |")
    if args.out:
        c.write_json(args.out, out)
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
