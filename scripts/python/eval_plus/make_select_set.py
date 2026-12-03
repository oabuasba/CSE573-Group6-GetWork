"""Draw a SELECTION query set for experiments, disjoint from every query of the baseline (offline).

Why: choosing among many variants on the test queries makes the winner look better than it is
(it is picked for those 60 queries). Experiments are compared on this separate set; only the
chosen change is then confirmed once on the untouched test set with eval_variant.sh.

The queries exclude the baseline's dev, test and human queries. Resumes are drawn from those
with an occupation label, postings from the baseline's 5000-posting pool, both seeded. The
seed of pair ids stays the baseline's, so every label is shared with the other folders.

  uv run python scripts/python/eval_plus/make_select_set.py --resumes 50 --postings 50
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

import pyarrow.parquet as pq

import _common as c


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--artifacts-dir", type=Path, default=Path("data/pipeline_run_v7"))
    ap.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    ap.add_argument("--resumes", type=int, default=50)
    ap.add_argument("--postings", type=int, default=50)
    ap.add_argument("--draw-seed", type=int, default=573, help="seed of this draw (not the pair-id seed)")
    ap.add_argument("--out", type=Path, default=Path("eval/plus/select/sets.json"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.out.exists() and not args.force:
        c.fail(f"{args.out} exists; experiments already use it (pass --force only to start over)")
    base_sets = c.read_json(args.base / "sets.json")
    used = {side: {q for stage in base_sets["stages"].values() for q in stage[side]}
            for side in ("resumes", "postings")}
    pool = c.read_json(args.base / "pool_postings.json")["ids"]
    t = pq.read_table(Path(args.processed_dir) / "resumes" / "resumes_clean.parquet", columns=["id", "first_label"])
    labeled = {i for i, lab in zip(t.column("id").to_pylist(), t.column("first_label").to_pylist()) if lab}
    resumes = sorted(set(c.read_documents(args.artifacts_dir, "resumes")) & labeled - used["resumes"])
    postings = sorted(set(pool) - used["postings"])
    rng = random.Random(args.draw_seed)
    out = {"seed": base_sets["seed"], "draw_seed": args.draw_seed, "base": str(args.base),
           "queries": {"resume_to_posting": sorted(rng.sample(resumes, args.resumes)),
                       "posting_to_resume": sorted(rng.sample(postings, args.postings))},
           "pool": pool}
    c.write_json(args.out, out)
    print(f"wrote {args.out}: {args.resumes} resume and {args.postings} posting queries, "
          f"disjoint from the {len(used['resumes'])} + {len(used['postings'])} baseline queries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
