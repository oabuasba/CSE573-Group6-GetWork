"""Controlled substitution test: React->Vue.js vs React->Java (user-run, real Voyager embeddings).

For each substitution (SOURCE, NEAR, FAR) the script picks resumes that list SOURCE and neither
NEAR nor FAR, swaps SOURCE for NEAR (a related skill, normally in the same cluster) and for FAR
(an unrelated one, normally in another cluster), rebuilds the Full and B2 texts exactly as
doc-embed does, embeds them, and re-ranks all postings. It measures, per system, how far the
resume's original top-10 postings move:

  overlap@10   share of the original top 10 still in the new top 10 (1 = nothing moved)
  rank drop    mean new rank of the original top 10 minus their old mean rank

A taxonomy that encodes skill similarity should give a small drop for NEAR and a large one for
FAR. B1+ (exact skill match) treats NEAR and FAR alike by design, so it is the control. The
headline number is the paired (FAR - NEAR) overlap gap per system, and Full's gap minus B2's.

Offline first: --check prints each skill's cluster and how many resumes qualify (no calls).
  uv run python scripts/python/eval_plus/substitution.py --check
  uv run python scripts/python/eval_plus/substitution.py --dry-run
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/substitution.py --n-resumes 30
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np

import _common as c
from getwork.docembed import documents, serialize, vectors
from getwork.embed import cache
from getwork.retrieval.b1plus import DEFAULT_WEIGHTS, jaccard, seniority_similarity, skill_keys, title_tokens
from getwork.taxonomy.model import OTHER, load_taxonomy

DEFAULT_SUBS = [
    {"source": "React", "near": "Vue.js", "far": "Java"},
    {"source": "MySQL", "near": "PostgreSQL", "far": "Photoshop"},
    {"source": "AWS", "near": "Azure", "far": "Salesforce"},
    {"source": "Angular", "near": "React", "far": "Tableau"},
    {"source": "Docker", "near": "Kubernetes", "far": "AutoCAD"},
    {"source": "Django", "near": "Flask", "far": "Jenkins"},
]
EMBED_SYSTEMS = ("Full", "B2")


def has(doc: dict, skill: str) -> bool:
    key = skill.casefold()
    return any(s.casefold() == key for s in doc["skills"])


def substituted(doc: dict, source: str, new: str, tax) -> dict:
    cluster = tax.lookup(new)
    item = {"skill": new, "cluster": cluster or OTHER, "via": "taxonomy" if cluster else "default"}
    key = source.casefold()
    return {**doc,
            "skills": [new if s.casefold() == key else s for s in doc["skills"]],
            "skill_clusters": [item if sc["skill"].casefold() == key else sc for sc in doc["skill_clusters"]]}


FULL_FORMAT: dict = {"name": "headers", "popular": {}}  # set in main from the tree's serialization_version


def texts_of(doc: dict, order: list[str], b2_order: str) -> dict[str, str]:
    """Full and B2 exactly as the tree built them (reserialize.py formats included)."""
    import reserialize

    return {
        "Full": reserialize.render(FULL_FORMAT["name"], doc, order, FULL_FORMAT["popular"]),
        "B2": serialize.serialize_b2(title=doc["title"], level=doc["level"],
                                     skill_clusters=doc["skill_clusters"], cluster_order=order, order=b2_order),
    }


class B1Scorer:
    """B1+ over all postings with the per-posting features computed once."""

    def __init__(self, postings: list[dict], w=DEFAULT_WEIGHTS) -> None:
        self.w = w
        self.feats = [(skill_keys(p["skills"]), title_tokens(p["title"]), str(p["level"])) for p in postings]

    def scores(self, doc: dict) -> np.ndarray:
        sk, tt, lv = skill_keys(doc["skills"]), title_tokens(doc["title"]), str(doc["level"])
        w = self.w
        return np.array([w.skills * jaccard(sk, ps) + w.title * jaccard(tt, pt)
                         + w.level * seniority_similarity(lv, pl) for ps, pt, pl in self.feats])


def ranks_of(scores: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """1-based rank of each target index in descending score order (ties broken by index)."""
    order = np.lexsort((np.arange(len(scores)), -scores))
    rank = np.empty(len(scores), dtype=int)
    rank[order] = np.arange(1, len(scores) + 1)
    return rank[targets]


def top_k(scores: np.ndarray, k: int) -> np.ndarray:
    return np.lexsort((np.arange(len(scores)), -scores))[:k]


def main(argv: list[str] | None = None, *, embed_client=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--artifacts-dir", type=Path, default=Path("data/pipeline_run_v7"))
    ap.add_argument("--subs-file", type=Path, default=None,
                    help='JSON list of {"source","near","far"}; default: the six built-in substitutions')
    ap.add_argument("--n-resumes", type=int, default=30, help="resumes per substitution")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", type=Path, default=Path("eval/plus/probes/substitution"))
    ap.add_argument("--embed-backend", default="voyager")
    ap.add_argument("--embed-model", default="qwen3-embedding-8b")
    ap.add_argument("--env-file", default=".env")
    ap.add_argument("--check", action="store_true", help="offline: clusters and qualifying resumes only")
    ap.add_argument("--dry-run", action="store_true", help="offline: count the texts to embed")
    ap.add_argument("--n-resamples", type=int, default=5000)
    args = ap.parse_args(argv)
    root = args.artifacts_dir
    subs = json.loads(args.subs_file.read_text()) if args.subs_file else DEFAULT_SUBS
    tax = load_taxonomy(root / "taxonomy" / "taxonomy.json")
    order = tax.cluster_names()
    summary = documents.read_documents_summary(root=root, source="resumes")
    b2_order = summary.get("b2_order", "grouped")
    fmt = summary.get("serialization_version", "").partition("+")[2] or "headers"
    FULL_FORMAT["name"] = fmt
    if fmt == "expand":
        import pyarrow.parquet as pq
        t = pq.read_table(root / "skills" / "skill_counts.parquet", columns=["skill", "df_total"])
        df = dict(zip(t.column("skill").to_pylist(), t.column("df_total").to_pylist()))
        FULL_FORMAT["popular"] = {cl.name: sorted(cl.skills, key=lambda s: -df.get(s, 0)) for cl in tax.clusters}
    print(f"tree {root}: Full format {fmt}, B2 order {b2_order}")
    resumes = c.read_documents(root, "resumes")

    rng = random.Random(args.seed)
    chosen: dict[str, list[str]] = {}
    print("| Source -> near / far | Clusters | Qualifying resumes |\n|---|---|---|")
    for sub in subs:
        name = f"{sub['source']}->{sub['near']}/{sub['far']}"
        ok = sorted(r for r, d in resumes.items()
                    if has(d, sub["source"]) and not has(d, sub["near"]) and not has(d, sub["far"]))
        chosen[name] = sorted(rng.sample(ok, min(args.n_resumes, len(ok))))
        clusters = " / ".join(f"{s}: {tax.lookup(sub[s]) or 'Other (unknown skill)'}" for s in ("source", "near", "far"))
        print(f"| {name} | {clusters} | {len(ok)} (using {len(chosen[name])}) |")
    n_texts = sum(len(v) for v in chosen.values()) * 3 * len(EMBED_SYSTEMS)
    print(f"\nplan: {n_texts} texts to embed with {args.embed_model} (cached in {args.out_dir / '_embed_cache'})")
    if args.check or args.dry_run:
        return 0
    if embed_client is None:
        c.require_user_run("substitution.py")
        from getwork.embed import factory

        ns = argparse.Namespace(embed_backend=args.embed_backend, embed_model=args.embed_model, device=None,
                                dtype=None, embed_batch_size=None, max_seq_length=None, env_file=args.env_file)
        embed_client = factory.make_embedding_client(args=ns, environ=__import__("os").environ).client

    postings = c.read_documents(root, "postings")
    vsets = {(src, s): vectors.read_system_vectors(root=root, source=src, system=s)
             for src in ("resumes", "postings") for s in EMBED_SYSTEMS}
    stored = vsets[("resumes", "Full")].meta["embedding"]
    if embed_client.info.as_dict().get("model") != stored.get("model") or embed_client.info.dim != stored.get("dim"):
        c.fail(f"embedding client {embed_client.info.as_dict()} differs from the stored vectors {stored}")
    post_ids = vsets[("postings", "Full")].ids
    post_list = [postings[i] for i in post_ids]
    row_of = {s: {i: n for n, i in enumerate(vsets[("resumes", s)].ids)} for s in EMBED_SYSTEMS}
    b1 = B1Scorer(post_list)

    jobs, mismatched = [], 0
    for sub in subs:
        name = f"{sub['source']}->{sub['near']}/{sub['far']}"
        for rid in chosen[name]:
            doc = resumes[rid]
            original = texts_of(doc, order, b2_order)
            mismatched += original["Full"] != doc["text_full"] or original["B2"] != doc["text_b2"]
            variants = {v: substituted(doc, sub["source"], sub[v], tax) for v in ("near", "far")}
            vt = {v: texts_of(d, order, b2_order) for v, d in variants.items()}
            vt["original"] = original
            jobs.append((sub, name, rid, doc, variants, vt))
    if mismatched:
        c.fail(f"{mismatched} rebuilt texts differ from the stored ones; serialization changed, stop")
    texts = sorted({t[s] for *_, vt in jobs for t in vt.values() for s in EMBED_SYSTEMS})
    vecs = cache.embed_cached(embed_client, texts, cache_dir=args.out_dir / "_embed_cache", chunk_size=64)
    vec_of = dict(zip(texts, vecs))

    rows = []
    for sub, name, rid, doc, variants, vtexts in jobs:
        for system in (*EMBED_SYSTEMS, "B1+"):
            if system == "B1+":
                base_scores = b1.scores(doc)
            else:
                q0 = vsets[("resumes", system)].vectors[row_of[system][rid]]
                base_scores = vsets[("postings", system)].vectors @ q0
            targets = top_k(base_scores, args.k)
            old_mean = float(ranks_of(base_scores, targets).mean())
            row = {"sub": name, "resume_id": rid, "system": system}
            if system != "B1+":  # the live embedding must reproduce the stored vector (about 1.0)
                row["identity_cosine"] = float(vec_of[vtexts["original"][system]] @ q0)
            for v in ("near", "far"):
                if system == "B1+":
                    s = b1.scores(variants[v])
                    cos = None
                else:
                    q = vec_of[vtexts[v][system]]
                    s = vsets[("postings", system)].vectors @ q
                    cos = float(q @ q0)
                new_top = set(top_k(s, args.k).tolist())
                row[f"{v}_overlap"] = len(new_top & set(targets.tolist())) / args.k
                row[f"{v}_rank_drop"] = float(ranks_of(s, targets).mean()) - old_mean
                row[f"{v}_cosine"] = cos
                row[f"{v}_cluster"] = tax.lookup(sub[v]) or OTHER
            row["source_cluster"] = tax.lookup(sub["source"]) or OTHER
            rows.append(row)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with open(args.out_dir / "rows.jsonl", "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")

    summary: dict = {"artifacts_dir": str(root), "k": args.k, "b2_order": b2_order, "by_sub": {}, "overall": {}}
    groups = sorted({r["sub"] for r in rows}) + ["ALL"]
    print("\n| Substitution | System | Overlap near | Overlap far | Near - far overlap (p) | Rank drop near | Rank drop far |")
    print("|---|---|---|---|---|---|---|")
    for g in groups:
        for system in (*EMBED_SYSTEMS, "B1+"):
            sel = [r for r in rows if r["system"] == system and (g == "ALL" or r["sub"] == g)]
            near = np.array([r["near_overlap"] for r in sel])
            far = np.array([r["far_overlap"] for r in sel])
            gap = c.paired_gap(near, far, n=args.n_resamples)
            drops = {v: float(np.median([r[f"{v}_rank_drop"] for r in sel])) for v in ("near", "far")}
            summary["by_sub" if g != "ALL" else "overall"].setdefault(g, {})[system] = {
                "near_overlap": float(near.mean()), "far_overlap": float(far.mean()), "near_minus_far": gap,
                "median_rank_drop": drops, "n": len(sel)}
            print(f"| {g} | {system} | {c.fmt(near.mean())} | {c.fmt(far.mean())} | {c.fmt(gap['diff'])} "
                  f"({c.fmt_p(gap['p'])}) | {c.fmt(drops['near'], 1)} | {c.fmt(drops['far'], 1)} |")
    ident = [r["identity_cosine"] for r in rows if "identity_cosine" in r]
    summary["identity_cosine_min"] = float(min(ident))
    print(f"\nIdentity check: min cosine of re-embedded original texts with the stored vectors "
          f"{min(ident):.4f} (expect about 1.0; much lower means the live embedding differs)")
    # the taxonomy effect: does Full separate near from far more than B2 does?
    by = {(r["sub"], r["resume_id"], r["system"]): r for r in rows}
    keys = sorted({(r["sub"], r["resume_id"]) for r in rows})
    sep = {s: np.array([by[(*k, s)]["near_overlap"] - by[(*k, s)]["far_overlap"] for k in keys]) for s in EMBED_SYSTEMS}
    effect = c.paired_gap(sep["Full"], sep["B2"], n=args.n_resamples)
    summary["taxonomy_effect_full_minus_b2"] = effect
    print(f"\nTaxonomy effect (Full separation minus B2 separation, overlap@{args.k}): "
          f"{c.fmt(effect['diff'])} [{c.fmt(effect['ci'][0])}, {c.fmt(effect['ci'][1])}], p {c.fmt_p(effect['p'])}, "
          f"n {effect['n']}")
    c.write_json(args.out_dir / "summary.json", summary)
    print(f"wrote {args.out_dir / 'summary.json'} and rows.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
