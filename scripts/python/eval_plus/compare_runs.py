"""Compare variant runs (top-N, k, B2 order) with the baseline on the same test queries (offline).

For every --run NAME=EVAL_DIR it prints the variant's settings (top-N, cluster config, b2_order,
share of skill mentions that fell into "Other"), its per-system nDCG@10 and P@10, and its
Full-B2 gap. It then compares each variant's Full and B2 with the baseline's Full and B2 query by
query: labels are the union of both folders' judge labels and the ideal ranking comes from the
union of both pools, so the two runs are scored on one scale (paired randomization test).

  uv run python scripts/python/eval_plus/compare_runs.py --base eval/preliminary_results \\
      --run b2record=eval/plus/runs/b2record --run top3000=eval/plus/runs/top3000_kmeans-01
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import _common as c


def settings(eval_dir: Path) -> dict:
    manifest = c.read_json(eval_dir / "run.json")
    docs = manifest.get("stamps", {}).get("documents", {})
    art = Path(manifest.get("artifacts_dir", ""))
    out = {"artifacts_dir": str(art), "b2_order": docs.get("b2_order"),
           "taxonomy_version": docs.get("taxonomy_version")}
    if art.name == "v7" and not art.exists():
        art = Path("data/pipeline_run_v7")  # the historical path of the committed v7 run
    counts = art / "skills" / "counts_summary.json"
    if counts.exists():
        out["top_n"] = c.read_json(counts).get("top_n")
    selection = art / "taxonomy" / "selection.json"
    if selection.exists():
        out["config_id"] = c.read_json(selection).get("config_id")
    for source in ("resumes", "postings"):
        path = art / "documents" / source / f"{source}_documents.jsonl"
        if path.exists():
            total = other = 0
            with open(path, encoding="utf-8") as f:
                for line in f:
                    for item in json.loads(line)["skill_clusters"]:
                        total += 1
                        other += item["cluster"] == "Other"
            out[f"other_share_{source}"] = other / total if total else None
    return out


def merged_labels(*dirs: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in dirs:
        for p, v in c.labels_table(d).items():
            out.setdefault(p, v)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--run", action="append", required=True, help="NAME=EVAL_DIR")
    ap.add_argument("--n-resamples", type=int, default=5000)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    runs = {"base": args.base}
    for item in args.run:
        name, _, folder = item.partition("=")
        if not name or not folder:
            c.fail(f"--run needs NAME=EVAL_DIR, got {item!r}")
        runs[name] = Path(folder)
    base = c.EvalRun.load(args.base)
    loaded = {name: c.EvalRun.load(folder) for name, folder in runs.items()}
    for name, run in loaded.items():
        if run.queries != base.queries or run.seed != base.seed:
            c.fail(f"run {name} sampled other test queries than the base; not comparable")
    report: dict = {"settings": {}, "within": {}, "vs_base": {}}

    print("# Variant runs\n")
    print("| Run | top-N | Config | b2_order | Other share (resumes / postings) |\n|---|---|---|---|---|")
    for name, folder in runs.items():
        s = settings(folder)
        report["settings"][name] = s
        print(f"| {name} | {s.get('top_n', '?')} | {s.get('config_id', '?')} | {s.get('b2_order')} | "
              f"{c.fmt(s.get('other_share_resumes'))} / {c.fmt(s.get('other_share_postings'))} |")

    for direction in c.DIRECTIONS:
        queries = base.queries[direction]
        print(f"\n## {direction}: within each run (its own labels and pool)\n")
        print("| Run | B1+ nDCG | B2 nDCG | Full nDCG | B2 P@10 | Full P@10 | Full-B2 nDCG (p) |")
        print("|---|---|---|---|---|---|---|")
        for name, run in loaded.items():
            scores, _ = c.per_query(run.top(direction), c.labels_table(runs[name]), queries)
            v = {s: {m: c.vector(scores[s], m, queries) for m in ("nDCG@10", "P@10")} for s in c.SYSTEMS}
            gap = c.paired_gap(v["Full"]["nDCG@10"], v["B2"]["nDCG@10"], n=args.n_resamples)
            report["within"].setdefault(name, {})[direction] = {
                "means": {s: {m: float(x.mean()) for m, x in d.items()} for s, d in v.items()},
                "Full-B2": gap}
            print(f"| {name} | " + " | ".join(c.fmt(v[s]["nDCG@10"].mean()) for s in c.SYSTEMS)
                  + f" | {c.fmt(v['B2']['P@10'].mean())} | {c.fmt(v['Full']['P@10'].mean())}"
                  + f" | {c.fmt(gap['diff'])} ({c.fmt_p(gap['p'])}) |")

        print(f"\n## {direction}: each variant against the base (shared labels and pool)\n")
        print("| Run | System | nDCG@10 base | nDCG@10 run | Diff | 95% CI | p |")
        print("|---|---|---|---|---|---|---|")
        for name, run in loaded.items():
            if name == "base":
                continue
            labels = merged_labels(args.base, runs[name])
            top_base, top_run = base.top(direction), run.top(direction)
            pool = {**{f"base:{s}": v for s, v in top_base.items()},
                    **{f"run:{s}": v for s, v in top_run.items()}}
            scores, missing = c.per_query(pool, labels, queries)
            for system in ("Full", "B2", "B1+"):
                a = c.vector(scores[f"run:{system}"], "nDCG@10", queries)
                b = c.vector(scores[f"base:{system}"], "nDCG@10", queries)
                gap = c.paired_gap(a, b, n=args.n_resamples)
                report["vs_base"].setdefault(name, {}).setdefault(direction, {})[system] = {
                    **gap, "base": float(b.mean()), "run": float(a.mean()), "unlabeled": missing}
                print(f"| {name} | {system} | {c.fmt(b.mean())} | {c.fmt(a.mean())} | {c.fmt(gap['diff'])} | "
                      f"[{c.fmt(gap['ci'][0])}, {c.fmt(gap['ci'][1])}] | {c.fmt_p(gap['p'])} |")
            if missing:
                print(f"\nnote: {missing} pooled pairs of {name} have no label and count as 0")
    if args.out:
        c.write_json(args.out, report)
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
