"""Experiment runner: rank many candidate systems on one query set, judge only unlabeled pairs.

A job file names a set of systems. Each system is either one retrieval system of an artifact tree
(B1+, B2 or Full, optionally with other B1+ weights) or a fusion of other systems in the job.
The runner ranks every system's top 10 for each query, pools them, takes every label already
paid for (any v7 folder, any earlier experiment), judges only the pairs nobody has labeled yet
with the two default judges (same rubric, same row format and files as `evaluate judge`, so
these labels are reused everywhere), and writes a leaderboard: nDCG@10, P@10 and MRR per
direction and over both, each system's paired difference from the reference system with a
randomization p value, and Holm-adjusted p values (many systems are compared at once).

Queries: "select" (default) is the selection set from make_select_set.py, which is disjoint from
the baseline's queries; use it to choose. "test" is the baseline's test set; use it once, to
confirm the chosen change. nDCG uses the pool of all systems in the job, so compare nDCG within a
job; P@10 does not depend on the pool.

Job file (JSON):
  {"name": "fusion", "queries": "select", "reference": "B2",
   "systems": {
     "B2":   {"tree": "data/pipeline_run_v7", "system": "B2"},
     "Full": {"tree": "data/pipeline_run_v7", "system": "Full"},
     "B1+ skills-heavy": {"tree": "data/pipeline_run_v7", "system": "B1+", "weights": [0.85, 0.1, 0.05]},
     "B2+Full": {"fuse": {"B2": 0.5, "Full": 0.5}, "method": "z"},
     "RRF": {"fuse": {"B2": 1, "Full": 1, "B1+ skills-heavy": 1}, "method": "rrf"}}}
A system whose tree does not exist yet is skipped with a note (so one job file can list variants
that are built later), as is every fusion that uses it.

  uv run python scripts/python/eval_plus/experiment.py scripts/python/eval_plus/jobs/fusion.json --dry-run
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/experiment.py scripts/python/eval_plus/jobs/fusion.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

import _common as c
from getwork.evaluation import defaults, judge_run, judges, llm_judge, pairs
from getwork.evaluation.judges import JudgeInfo, PairText
from getwork.retrieval.b1plus import B1PlusWeights, DEFAULT_WEIGHTS, jaccard, seniority_similarity, skill_keys, title_tokens

LABEL_STORE = Path("eval/plus/labels")
LABEL_SOURCES = ("eval/preliminary_results", "eval/other", "eval/plus")
RRF_K = 60
K = 10


# ---------------------------------------------------------------- inputs

def load_queries(kind: str, base: Path, select_file: Path) -> tuple[int, dict[str, list[str]], list[str]]:
    if kind == "select":
        if not select_file.exists():
            c.fail(f"{select_file} not found; run make_select_set.py first")
        s = c.read_json(select_file)
        return s["seed"], s["queries"], s["pool"]
    if kind == "test":
        sets = c.read_json(base / "sets.json")
        test = sets["stages"]["test"]
        pool = c.read_json(base / "pool_postings.json")["ids"]
        return sets["seed"], {"resume_to_posting": test["resumes"], "posting_to_resume": test["postings"]}, pool
    c.fail(f"queries must be select or test, got {kind!r}")
    raise AssertionError


class Tree:
    """One artifact tree: documents and (lazily, memory-mapped) document vectors."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.docs = {s: c.read_documents(root, s) for s in ("resumes", "postings")}
        self._vectors: dict[tuple[str, str], tuple[np.ndarray, dict[str, int]]] = {}

    def vectors(self, source: str, system: str) -> tuple[np.ndarray, dict[str, int]]:
        key = (source, system)
        if key not in self._vectors:
            folder = self.root / "documents" / source
            stem = f"{source}_{system.lower()}"
            ids = json.loads((folder / f"{stem}_ids.json").read_text())
            ids = ids["ids"] if isinstance(ids, dict) else ids
            matrix = np.load(folder / f"{stem}.npy", mmap_mode="r")
            if len(ids) != matrix.shape[0]:
                c.fail(f"{folder}/{stem}: {len(ids)} ids but {matrix.shape[0]} vectors")
            self._vectors[key] = (matrix, {i: n for n, i in enumerate(ids)})
        return self._vectors[key]


def b1_scores(query: dict, cands: list[dict], w: B1PlusWeights, query_is_resume: bool) -> np.ndarray:
    sk, tt, lv = skill_keys(query["skills"]), title_tokens(query["title"]), str(query["level"])
    out = np.empty(len(cands), dtype=np.float32)
    for n, d in enumerate(cands):
        a, b = (lv, str(d["level"])) if query_is_resume else (str(d["level"]), lv)
        out[n] = (w.skills * jaccard(sk, skill_keys(d["skills"])) + w.title * jaccard(tt, title_tokens(d["title"]))
                  + w.level * seniority_similarity(a, b))
    return out


def base_scores(spec: dict, tree: Tree, direction: str, queries: list[str], cands: list[str]) -> np.ndarray:
    q_src, c_src = ("resumes", "postings") if direction == "resume_to_posting" else ("postings", "resumes")
    system = spec["system"]
    if system in ("Full", "B2"):
        qm, qi = tree.vectors(q_src, system)
        cm, ci = tree.vectors(c_src, system)
        q = np.asarray(qm[[qi[x] for x in queries]], dtype=np.float32)
        cand = np.asarray(cm[[ci[x] for x in cands]], dtype=np.float32)
        return q @ cand.T
    if system == "B1+":
        w = B1PlusWeights(*spec["weights"]) if "weights" in spec else DEFAULT_WEIGHTS
        cdocs = [tree.docs[c_src][x] for x in cands]
        return np.stack([b1_scores(tree.docs[q_src][x], cdocs, w, direction == "resume_to_posting") for x in queries])
    c.fail(f"unknown system {system!r} (use B1+, B2 or Full)")
    raise AssertionError


def fuse(parts: dict[str, float], scores: dict[str, np.ndarray], method: str) -> np.ndarray:
    total = None
    for name, weight in parts.items():
        s = scores[name]
        if method == "z":
            sd = s.std(axis=1, keepdims=True)
            part = (s - s.mean(axis=1, keepdims=True)) / np.where(sd > 0, sd, 1)
        elif method == "rrf":
            order = np.argsort(-s, axis=1, kind="stable")
            ranks = np.empty_like(order)
            np.put_along_axis(ranks, order, np.arange(1, s.shape[1] + 1)[None, :].repeat(s.shape[0], 0), axis=1)
            part = 1.0 / (RRF_K + ranks)
        else:
            c.fail(f"fusion method must be z or rrf, got {method!r}")
        total = weight * part if total is None else total + weight * part
    return total


def top_ids(scores: np.ndarray, cands: list[str], k: int = K) -> list[list[str]]:
    order = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    return [[cands[j] for j in row] for row in order]


# ---------------------------------------------------------------- labels

def label_dirs(store: Path) -> list[Path]:
    """Every folder that holds judge rows of v7 pairs (eval/other: only the v7 runs), and the store."""
    found = [store] if (store / "judges").is_dir() else []
    for root in LABEL_SOURCES:
        for path in sorted(Path(root).rglob("judges")) if Path(root).exists() else []:
            folder = path.parent
            if "eval/other/" in str(folder) and not folder.name.startswith("v7"):
                continue
            if folder.resolve() != store.resolve():
                found.append(folder)
    return found


def job_judges(job: dict) -> list[tuple[str, str, str]]:
    """The job's two judges as (id, model, family); default gemma (judge-a) + llama (judge-b).

    A job may set "judges": [{"id": ..., "model": ..., "family": ...}, ...] (exactly two, different
    families). Labels are looked up by model, so earlier rows of that model under the same rubric are
    reused wherever they were stored; the id only names the file new rows are written to.
    """
    spec = job.get("judges")
    if not spec:
        return list(zip(defaults.DEFAULT_JUDGE_IDS, defaults.DEFAULT_JUDGE_MODELS, defaults.DEFAULT_JUDGE_FAMILIES))
    out = [(j["id"], j["model"], j["family"]) for j in spec]
    if len(out) != 2 or len({j[0] for j in out}) != 2 or len({j[2] for j in out}) != 2:
        c.fail("job 'judges' must list two judges with different ids and different families")
    return out


def gather_labels(rubric_hash: str, store: Path, judges_: list[tuple[str, str, str]] | None = None
                  ) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
    models = [m for _, m, _ in (judges_ or job_judges({}))]
    rows = c.read_rows(p for d in label_dirs(store) for p in c.judge_files(d))
    per_model = {m: c.ok_labels(rows, model=m, rubric_hash=rubric_hash) for m in models}
    a, b = (per_model[m] for m in models)
    return c.min_labels(a, b), per_model


def judge_missing(missing: dict[str, tuple[str, str]], rubric, args, per_model: dict[str, dict[str, int]],
                  client_factory=None, judges_: list[tuple[str, str, str]] | None = None) -> None:
    texts = {"resumes": c.read_texts(args.processed_dir, "resumes", {r for r, _ in missing.values()}),
             "postings": c.read_texts(args.processed_dir, "postings", {p for _, p in missing.values()})}
    for judge_id, model, family in judges_ or job_judges({}):
        todo = sorted(p for p in missing if p not in per_model[model])
        if not todo:
            continue
        if client_factory:
            client, backend = client_factory(model), "fake"
        else:
            client, backend = c.make_llm(model, args.env_file)
        judge = llm_judge.LLMJudge(client, JudgeInfo(id=judge_id, model=model, family=family, backend=backend),
                                   rubric, reasoning_effort=defaults.resolve_reasoning(model))
        batch = [PairText(p, texts["resumes"][missing[p][0]], texts["postings"][missing[p][1]]) for p in todo]
        run = judge_run.run_judge(judge, batch, path=args.label_store / "judges" / f"{judge_id}.jsonl",
                                  rubric=rubric, workers=args.workers, progress_every=50)
        print(f"[{judge_id} {model}] judged {run.n_ok} ok, {run.n_failed} failed", file=sys.stderr)
        if run.fatal:
            c.fail(f"judge {model} stopped: {run.fatal}", code=3)


# ---------------------------------------------------------------- report

def holm(pvalues: dict[str, float]) -> dict[str, float]:
    ordered = sorted(pvalues.items(), key=lambda kv: kv[1])
    out, running = {}, 0.0
    for i, (name, p) in enumerate(ordered):
        running = max(running, min(1.0, (len(ordered) - i) * p))
        out[name] = running
    return out


def plan_job(job_path: Path, args: argparse.Namespace) -> dict:
    """Rank every available system of a job and find the pooled pairs without a min-of-two label.

    args needs base, select_file and label_store. Returns name, job, kind, ref, rubric, queries,
    specs, top (direction -> system -> query -> pair ids), pair_docs, labels, per_model, missing, judges.
    """
    job = json.loads(Path(job_path).read_text())
    name, kind, ref = job["name"], job.get("queries", "select"), job.get("reference")
    rubric = judges.load_rubric(Path(job["rubric_file"]) if job.get("rubric_file") else None)
    seed, queries, pool = load_queries(kind, args.base, args.select_file)

    specs: dict[str, dict] = {}
    for sys_name, spec in job["systems"].items():
        if "fuse" in spec:
            gone = [p for p in spec["fuse"] if p not in specs]
            if gone:
                print(f"note: skipping {sys_name!r}: uses {gone} (missing or defined later)", file=sys.stderr)
                continue
        elif not (Path(spec["tree"]) / "documents").exists():
            print(f"note: skipping {sys_name!r}: tree {spec['tree']} not built yet", file=sys.stderr)
            continue
        elif spec.get("system") in ("Full", "B2") and not all(
                (Path(spec["tree"]) / "documents" / src / f"{src}_{spec['system'].lower()}.npy").exists()
                for src in ("resumes", "postings")):
            print(f"note: skipping {sys_name!r}: tree {spec['tree']} has no {spec['system']} vectors yet "
                  "(embed it: batch_more.sh embed, collect, finish_trees.sh)", file=sys.stderr)
            continue
        specs[sys_name] = spec
    if ref not in specs:
        c.fail(f"reference system {ref!r} is not available in this job")

    trees: dict[str, Tree] = {}
    for spec in specs.values():
        if "tree" in spec and spec["tree"] not in trees:
            trees[spec["tree"]] = Tree(Path(spec["tree"]))
    first = next(iter(trees.values()))
    for t in trees.values():
        for source in ("resumes", "postings"):
            if set(t.docs[source]) != set(first.docs[source]):
                c.fail(f"{t.root} has other {source} ids than {first.root}; trees must share one corpus")
    cands = {"resume_to_posting": list(pool), "posting_to_resume": sorted(first.docs["resumes"])}

    top: dict[str, dict[str, dict[str, list[str]]]] = {d: {} for d in c.DIRECTIONS}  # direction -> system -> q -> pids
    for direction in c.DIRECTIONS:
        qs, cs = queries[direction], cands[direction]
        scores: dict[str, np.ndarray] = {}
        for sys_name, spec in specs.items():
            if "fuse" in spec:
                scores[sys_name] = fuse(spec["fuse"], scores, spec.get("method", "z"))
            else:
                scores[sys_name] = base_scores(spec, trees[spec["tree"]], direction, qs, cs)
            ids = top_ids(scores[sys_name], cs)
            top[direction][sys_name] = {
                q: [pairs.make_pair_id(seed, *pairs.pair_key(direction, q, d)) for d in row]
                for q, row in zip(qs, ids)}
            for q, row in zip(qs, ids):
                for d in row:
                    key = pairs.pair_key(direction, q, d)
                    top.setdefault("_docs", {})[pairs.make_pair_id(seed, *key)] = key
    pair_docs = top.pop("_docs")

    judges_ = job_judges(job)
    labels, per_model = gather_labels(rubric.hash, args.label_store, judges_)
    missing = {p: k for p, k in pair_docs.items() if p not in labels}
    return {"judges": judges_, "name": name, "job": job, "kind": kind, "ref": ref, "rubric": rubric, "queries": queries,
            "specs": specs, "top": top, "pair_docs": pair_docs, "labels": labels, "per_model": per_model,
            "missing": missing}


def main(argv: list[str] | None = None, *, client_factory=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", type=Path)
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--select-file", type=Path, default=Path("eval/plus/select/sets.json"))
    ap.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    ap.add_argument("--label-store", type=Path, default=LABEL_STORE,
                    help="where new judge rows go (default eval/plus/labels)")
    ap.add_argument("--out-root", type=Path, default=Path("eval/plus/experiments"))
    ap.add_argument("--max-new-pairs", type=int, default=3000, help="refuse to judge more new pairs than this")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--n-resamples", type=int, default=5000)
    ap.add_argument("--env-file", default=".env")
    ap.add_argument("--dry-run", action="store_true", help="rank and count new pairs; no judging")
    args = ap.parse_args(argv)
    plan = plan_job(args.job, args)
    name, job, kind, ref, rubric = (plan[k] for k in ("name", "job", "kind", "ref", "rubric"))
    queries, specs, top, pair_docs = (plan[k] for k in ("queries", "specs", "top", "pair_docs"))
    labels, per_model, missing, judges_ = plan["labels"], plan["per_model"], plan["missing"], plan["judges"]
    calls = sum(1 for p in missing for _, m, _ in judges_ if p not in per_model[m])
    print(f"job {name}: {len(specs)} systems, {sum(len(v) for v in queries.values())} queries ({kind}), "
          f"{len(pair_docs)} pooled pairs, {len(pair_docs) - len(missing)} already labeled, "
          f"{len(missing)} new pairs = {calls} judge calls; judges " + " + ".join(m for _, m, _ in judges_))
    if args.dry_run:
        return 0
    if missing:
        if len(missing) > args.max_new_pairs:
            c.fail(f"{len(missing)} new pairs exceed --max-new-pairs {args.max_new_pairs}")
        if client_factory is None:
            c.require_user_run("experiment.py")
        judge_missing(missing, rubric, args, per_model, client_factory, judges_)
        labels, per_model = gather_labels(rubric.hash, args.label_store, judges_)

    out_dir = args.out_root / name
    results: dict = {"job": job, "queries": kind, "rubric_hash": rubric.hash,
                     "judges": [m for _, m, _ in judges_], "directions": {}}
    lines = [f"# Experiment: {name} ({kind} queries, reference {ref})", "",
             "Judges (min of two): " + " + ".join(m for _, m, _ in judges_), "",
             job.get("description", ""), ""]
    combined: dict[str, dict[str, np.ndarray]] = {s: {} for s in specs}
    for direction in c.DIRECTIONS:
        qs = queries[direction]
        scored, unlabeled = c.per_query(top[direction], labels, qs)
        res = {}
        for s in specs:
            for m in ("nDCG@10", "P@10", "MRR"):
                v = c.vector(scored[s], m, qs)
                combined[s][m] = np.concatenate([combined[s].get(m, np.array([])), v])
                res.setdefault(s, {})[m] = float(v.mean())
            res[s]["vs_ref"] = c.paired_gap(c.vector(scored[s], "nDCG@10", qs), c.vector(scored[ref], "nDCG@10", qs),
                                            n=args.n_resamples) if s != ref else None
        adj = holm({s: r["vs_ref"]["p"] for s, r in res.items() if r["vs_ref"]})
        for s in adj:
            res[s]["vs_ref"]["p_holm"] = adj[s]
        results["directions"][direction] = {"systems": res, "unlabeled_pairs": unlabeled}
    res = {}
    for s in specs:
        res[s] = {m: float(v.mean()) for m, v in combined[s].items()}
        res[s]["vs_ref"] = (c.paired_gap(combined[s]["nDCG@10"], combined[ref]["nDCG@10"], n=args.n_resamples)
                            if s != ref else None)
    adj = holm({s: r["vs_ref"]["p"] for s, r in res.items() if r["vs_ref"]})
    for s in adj:
        res[s]["vs_ref"]["p_holm"] = adj[s]
    results["directions"]["both"] = {"systems": res}
    for direction in ("both", *c.DIRECTIONS):
        block = results["directions"][direction]["systems"]
        lines += [f"## {direction}", "", "| System | nDCG@10 | P@10 | MRR | nDCG vs ref | 95% CI | p | p (Holm) |",
                  "|---|---|---|---|---|---|---|---|"]
        for s in sorted(block, key=lambda s: -block[s]["nDCG@10"]):
            r, g = block[s], block[s]["vs_ref"]
            gap = (f"{c.fmt(g['diff'])} | [{c.fmt(g['ci'][0])}, {c.fmt(g['ci'][1])}] | {c.fmt_p(g['p'])} | "
                   f"{c.fmt_p(g['p_holm'])}") if g else "reference | | | "
            lines.append(f"| {s} | {c.fmt(r['nDCG@10'])} | {c.fmt(r['P@10'])} | {c.fmt(r['MRR'])} | {gap} |")
        lines.append("")
    unl = {d: results["directions"][d]["unlabeled_pairs"] for d in c.DIRECTIONS}
    if any(unl.values()):
        lines.append(f"Note: unlabeled pooled pairs (failed judge calls, counted as 0): {unl}. Re-run to retry them.")
    out_dir.mkdir(parents=True, exist_ok=True)
    c.write_json(out_dir / "results.json", results)
    c.write_json(out_dir / "topk.json", top)
    (out_dir / "leaderboard.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"wrote {out_dir}/leaderboard.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
