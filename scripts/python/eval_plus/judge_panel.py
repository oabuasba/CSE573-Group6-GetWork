"""Judge panel: agreement among every judge run, and whether the system ranking survives (offline).

Without human labels the best evidence that the judge labels are usable is that the conclusion
does not depend on which judge, or which combination of judges, produced them. This script
collects every rater (a model, in a run folder, under one rubric hash) that labeled the test
pairs of --base, then reports:

  1. each rater's label distribution;
  2. pairwise agreement and Cohen kappa (plain and quadratic) on shared pairs, and Fleiss kappa
     over the pairs every distinct model labeled;
  3. for each labeling (each rater alone, the project's min-of-two rule, the median of all
     distinct models) and each direction: nDCG@10 and P@10 per system and the Full-B2, B2-B1+
     and Full-B1+ gaps with paired randomization p values;
  4. a robustness line per gap: under how many labelings it has the same sign.

Extra folders come from third_judge.sh (another model in the judge-a slot), repeat_judge.sh
(the same models again, for test-retest) or rubric_sensitivity.sh (another rubric; pass its
hash with --rubric-hash).

  uv run python scripts/python/eval_plus/judge_panel.py --base eval/preliminary_results \\
      --dir eval/plus/judges/<model> --out eval/plus/reports/judge_panel.json
"""

from __future__ import annotations

import argparse
from pathlib import Path

import _common as c

FULL_COVERAGE = 0.95


def collect_raters(base: Path, extra: list[Path], rubric_hash: str) -> dict[str, dict[str, int]]:
    raters: dict[str, dict[str, int]] = {}
    texts: dict[str, dict[str, str]] = {}
    for folder in [base, *extra]:
        rows = c.read_rows(c.judge_files(folder))
        for model in sorted({r.get("model") for r in rows if r.get("rubric_hash") == rubric_hash} - {None}):
            best = c.judge_run.best_rows([r for r in rows if r.get("model") == model], rubric_hash)
            ok = {p: r for p, r in best.items() if r.get("status") == "ok"}
            if not ok:
                continue
            rationale = {p: r.get("rationale", "") for p, r in ok.items()}
            # A seeded copy of an earlier rater repeats its rows word for word; a real re-run does not.
            if any(name.split("@", 1)[0] == model and all(texts[name].get(p) == t for p, t in rationale.items())
                   for name in raters):
                continue
            name = model if folder == base else f"{model}@{folder.name}"
            if name in raters:
                name = f"{model}@{folder}"
            raters[name] = {p: int(r["effective_label"]) for p, r in ok.items()}
            texts[name] = rationale
    return raters


def distinct_models(raters: dict[str, dict[str, int]]) -> list[str]:
    """One rater per model: the first one found (the base folder comes first)."""
    seen, out = set(), []
    for name in raters:
        model = name.split("@", 1)[0]
        if model not in seen:
            seen.add(model)
            out.append(name)
    return out


def labelings(raters: dict[str, dict[str, int]], base_pair: list[str]) -> dict[str, dict[str, int]]:
    """Rankings are only scored from raters that labeled (nearly) every test pair."""
    out = {f"alone:{name}": labels for name, labels in raters.items()}
    if len(base_pair) == 2:
        out[f"min({base_pair[0]},{base_pair[1]})"] = c.min_labels(raters[base_pair[0]], raters[base_pair[1]])
    models = distinct_models(raters)
    if len(models) >= 3:
        out[f"median({len(models)} models)"] = c.median_labels([raters[m] for m in models])
        out[f"min({len(models)} models)"] = {
            p: min(raters[m][p] for m in models)
            for p in set.intersection(*(set(raters[m]) for m in models))
        }
    return out


def score_labeling(run: c.EvalRun, labels: dict[str, int], n: int) -> dict:
    result = {}
    for direction in c.DIRECTIONS:
        top = run.top(direction)
        scores, missing = c.per_query(top, labels, run.queries[direction])
        queries = [q for q in run.queries[direction] if all(q in scores[s] for s in c.SYSTEMS)]
        means = {s: {m: float(c.vector(scores[s], m, queries).mean()) for m in ("nDCG@10", "P@10")}
                 for s in c.SYSTEMS}
        gaps = {f"{a}-{b}": c.paired_gap(c.vector(scores[a], "nDCG@10", queries),
                                         c.vector(scores[b], "nDCG@10", queries), n=n)
                for a, b in c.GAPS}
        result[direction] = {"means": means, "gaps": gaps, "unlabeled_pairs": missing,
                             "n_queries": len(queries)}
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--dir", type=Path, action="append", default=[], dest="dirs")
    ap.add_argument("--rubric-hash", default=None, help="default: the base folder's frozen hash")
    ap.add_argument("--n-resamples", type=int, default=5000)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    run = c.EvalRun.load(args.base)
    rubric_hash = args.rubric_hash or run.rubric_hash
    if rubric_hash is None:
        c.fail("no --rubric-hash and the base folder has no rubric_frozen.json")
    test_pairs = set(run.pair_docs())
    raters = {k: {p: v for p, v in labels.items() if p in test_pairs}
              for k, labels in collect_raters(args.base, args.dirs, rubric_hash).items()}
    raters = {k: v for k, v in raters.items() if v}
    if not raters:
        c.fail(f"no judge rows under {rubric_hash} for the test pairs of {args.base}")
    base_pair = [n for n in raters if "@" not in n][:2]
    full = {k: v for k, v in raters.items() if len(v) >= FULL_COVERAGE * len(test_pairs)}
    partial = sorted(set(raters) - set(full))

    print(f"# Judge panel ({rubric_hash}, {len(test_pairs)} test pairs)\n")
    print("| Rater | Labeled | 0 | 1 | 2 |\n|---|---|---|---|---|")
    for name, labels in raters.items():
        dist = [sum(v == x for v in labels.values()) for x in (0, 1, 2)]
        print(f"| {name} | {len(labels)} | {dist[0]} | {dist[1]} | {dist[2]} |")

    names = list(raters)
    pairwise = {}
    print("\n| Rater A | Rater B | n | Agree | Kappa | Quadratic kappa |\n|---|---|---|---|---|---|")
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            k = c.kappa(raters[a], raters[b])
            pairwise[f"{a} | {b}"] = k
            print(f"| {a} | {b} | {k['n']} | {c.fmt(k['agree'])} | {c.fmt(k['kappa'])} | "
                  f"{c.fmt(k['kappa_quadratic'])} |")
    models = distinct_models(full) or distinct_models(raters)
    shared = sorted(set.intersection(*(set(raters[m]) for m in models)))
    fleiss = c.fleiss_kappa([[raters[m][p] for m in models] for p in shared])
    print(f"\nFleiss kappa over {len(models)} distinct models on {len(shared)} shared pairs: {c.fmt(fleiss)}")

    results = {}
    if partial:
        print(f"\nnote: {partial} labeled under {FULL_COVERAGE:.0%} of the test pairs; they are in the "
              "agreement tables only, not in the ranking tables")
    for name, labels in labelings(full, [n for n in base_pair if n in full]).items():
        results[name] = score_labeling(run, labels, args.n_resamples)
    for direction in c.DIRECTIONS:
        print(f"\n## {direction}: nDCG@10 per labeling\n")
        print("| Labeling | Queries | Unlabeled | B1+ | B2 | Full | Full-B2 (p) | B2-B1+ (p) |")
        print("|---|---|---|---|---|---|---|---|")
        for name, res in results.items():
            r = res[direction]
            m, g = r["means"], r["gaps"]
            print(f"| {name} | {r['n_queries']} | {r['unlabeled_pairs']} | "
                  + " | ".join(c.fmt(m[s]["nDCG@10"]) for s in c.SYSTEMS)
                  + f" | {c.fmt(g['Full-B2']['diff'])} ({c.fmt_p(g['Full-B2']['p'])})"
                  + f" | {c.fmt(g['B2-B1+']['diff'])} ({c.fmt_p(g['B2-B1+']['p'])}) |")
    print("\n## Robustness (sign of the nDCG@10 gap across labelings)\n")
    robust = {}
    for direction in c.DIRECTIONS:
        for a, b in c.GAPS:
            gap = f"{a}-{b}"
            diffs = [res[direction]["gaps"][gap]["diff"] for res in results.values()]
            sig = sum(res[direction]["gaps"][gap]["p"] < 0.05 for res in results.values())
            pos = sum(d > 0 for d in diffs)
            robust[f"{direction}:{gap}"] = {"positive": pos, "total": len(diffs), "p_below_0.05": sig}
            print(f"- {direction} {gap}: positive under {pos}/{len(diffs)} labelings, "
                  f"p<0.05 under {sig}/{len(diffs)}")
    if args.out:
        c.write_json(args.out, {"rubric_hash": rubric_hash, "raters": {k: len(v) for k, v in raters.items()},
                                "pairwise": pairwise, "fleiss": {"kappa": fleiss, "n_pairs": len(shared),
                                                                 "models": models},
                                "labelings": results, "robustness": robust})
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
