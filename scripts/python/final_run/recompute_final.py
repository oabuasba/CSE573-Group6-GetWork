"""Recompute the final comparison (eval/final) from the saved top-10 lists and the saved judge labels.

Offline: no embeddings, no judge calls. Reads eval/final/{topk,sets,run,job,results}.json and the
judge rows under eval/plus/labels (and the other label folders `experiment.py` searches), applies the
min-of-two rule, and recomputes nDCG@10, P@10 and MRR per direction and over both, plus the paired
randomization gap of each system to B2 with Holm adjustment. Prints the table and compares every
number with the saved results.json (means must agree to 1e-9; the randomization p values are
printed next to the saved ones, they agree up to resampling noise). Nothing is written.

  uv run python scripts/python/final_run/recompute_final.py [--final-dir eval/final]
      [--label-store eval/plus/labels] [--n-resamples 5000]

Exit 0 when every mean matches, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval_plus"))
import _common as c  # noqa: E402
import experiment  # noqa: E402

METRICS = ("nDCG@10", "P@10", "MRR")
REFERENCE = "B2"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--final-dir", type=Path, default=Path("eval/final"))
    ap.add_argument("--label-store", type=Path, default=Path("eval/plus/labels"))
    ap.add_argument("--n-resamples", type=int, default=5000)
    args = ap.parse_args(argv)
    read = lambda name: json.loads((args.final_dir / name).read_text(encoding="utf-8"))  # noqa: E731
    run, sets, job, saved, top = (read(n) for n in ("run.json", "sets.json", "job.json", "results.json", "topk.json"))
    test = sets["stages"]["test"]
    queries = {"resume_to_posting": test["resumes"], "posting_to_resume": test["postings"]}
    labels, _ = experiment.gather_labels(run["rubric_hash"], args.label_store, experiment.job_judges(job))
    systems = list(job["systems"])

    new: dict[str, dict] = {}
    combined = {s: {m: np.array([]) for m in METRICS} for s in systems}
    for direction in c.DIRECTIONS:
        scored, unlabeled = c.per_query(top[direction], labels, queries[direction])
        if unlabeled:
            print(f"warning: {unlabeled} unlabeled pooled pairs in {direction}", file=sys.stderr)
        block = {}
        for s in systems:
            block[s] = {m: float(c.vector(scored[s], m, queries[direction]).mean()) for m in METRICS}
            for m in METRICS:
                combined[s][m] = np.concatenate([combined[s][m], c.vector(scored[s], m, queries[direction])])
        gaps = {s: c.paired_gap(c.vector(scored[s], "nDCG@10", queries[direction]),
                                c.vector(scored[REFERENCE], "nDCG@10", queries[direction]), n=args.n_resamples)
                for s in systems if s != REFERENCE}
        adj = experiment.holm({s: g["p"] for s, g in gaps.items()})
        for s, g in gaps.items():
            block[s]["vs_ref"] = {**g, "p_holm": adj[s]}
        new[direction] = block
    both = {s: {m: float(combined[s][m].mean()) for m in METRICS} for s in systems}
    gaps = {s: c.paired_gap(combined[s]["nDCG@10"], combined[REFERENCE]["nDCG@10"], n=args.n_resamples)
            for s in systems if s != REFERENCE}
    adj = experiment.holm({s: g["p"] for s, g in gaps.items()})
    for s, g in gaps.items():
        both[s]["vs_ref"] = {**g, "p_holm": adj[s]}
    new["both"] = both

    bad = 0
    for direction in ("both", *c.DIRECTIONS):
        print(f"\n{direction}\n{'system':<6}{'nDCG@10':>9}{'P@10':>8}{'MRR':>8}{'gap vs B2':>11}{'p (new/saved)':>22}")
        for s in systems:
            ours, theirs = new[direction][s], saved["directions"][direction]["systems"][s]
            for m in METRICS:
                if abs(ours[m] - theirs[m]) > 1e-9:
                    bad += 1
                    print(f"MISMATCH {direction} {s} {m}: {ours[m]} vs saved {theirs[m]}")
            g, sg = ours.get("vs_ref"), theirs.get("vs_ref")
            gap = f"{g['diff']:+.3f}" if g else "ref"
            p = f"{g['p_holm']:.4f}/{sg['p_holm']:.4f}" if g and sg else ""
            print(f"{s:<6}{ours['nDCG@10']:>9.3f}{ours['P@10']:>8.3f}{ours['MRR']:>8.3f}{gap:>11}{p:>22}")
    print("\nall means match the saved results.json" if not bad else f"\n{bad} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
