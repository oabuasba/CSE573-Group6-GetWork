"""Judge probes: checks of the LLM judges that need no human labels (user-run, real Voyager calls).

Each mode asks the judges about pairs whose right answer is known by construction, or whose
answer should not change, and measures how often the judges behave as they should:

  swap      the same test pairs with the POSTING shown before the RESUME. The label should not
            change; disagreement with the original label is order (position) sensitivity.
  repeat    the same test pairs again in the normal order: test-retest stability at temperature 0
            (provider nondeterminism). This is the ceiling for any agreement you can expect.
  negative  random resume/posting pairs that share no skill and no title word. The right label is
            0; label 2 here is a false positive.
  ablate    test pairs both judges labeled 2, with every posting skill deleted from the resume
            text. The label should drop; staying at 2 means the judge is not reading skills.

Rows go to OUT_DIR/<mode>/<model>.jsonl and are resumable (a re-run only retries missing or
failed items). The summary is OUT_DIR/summary.json. Use --dry-run to print the call count.

  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/judge_probes.py --mode all --n 100
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

import _common as c
from getwork.evaluation import defaults, judges
from getwork.retrieval.b1plus import jaccard, skill_keys, title_tokens

MODES = ("swap", "repeat", "negative", "ablate")  # what --mode all runs
# ablate_base: the ablate items with the full resume, the control for "did deleting the skills lower the
# label" under a rubric that has no earlier labels. Not in "all" (v1 already has those labels).
ALL_MODES = (*MODES, "ablate_base")
# Each mode's item seed is its position in MODES (as in the first runs); ablate_base shares ablate's items.
SEED_INDEX = {"swap": 0, "repeat": 1, "negative": 2, "ablate": 3, "ablate_base": 3}
MIN_ABLATED = 3


def parse_modes(text: str) -> tuple[str, ...]:
    if text == "all":
        return MODES
    modes = tuple(m.strip() for m in text.split(",") if m.strip())
    bad = [m for m in modes if m not in ALL_MODES]
    if bad or not modes:
        c.fail(f"--mode takes all or a comma list of {', '.join(ALL_MODES)}; got {text!r}")
    return modes


def item_plans(modes: tuple[str, ...], args: argparse.Namespace, run: c.EvalRun,
               select_labels: dict[str, dict[str, int]], seed: int) -> dict[str, list[dict]]:
    """Items per mode; chosen with the selection rubric's labels, so every rubric sees the same items."""
    plans = {}
    for mode in modes:
        base_mode = "ablate" if mode == "ablate_base" else mode
        items = build_items(base_mode, args, run, select_labels, random.Random(seed * 1000 + SEED_INDEX[mode]))
        if mode == "ablate_base":
            items = [{k: v for k, v in it.items() if k != "resume_override"} for it in items]
        plans[mode] = items
    return plans


def strip_skills(text: str, skills: list[str]) -> tuple[str, list[str]]:
    """text without whole-word, case-insensitive mentions of skills; and the skills removed."""
    removed = []
    for skill in sorted({s for s in skills if len(s.strip()) > 1}, key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(skill.strip())}(?!\w)", re.IGNORECASE)
        text, count = pattern.subn("", text)
        if count:
            removed.append(skill)
    return text, removed


def build_items(mode: str, args: argparse.Namespace, run: c.EvalRun, base_labels: dict[str, dict[str, int]],
                rng: random.Random) -> list[dict]:
    pair_docs = run.pair_docs()
    labeled = sorted(p for p in pair_docs if all(p in lab for lab in base_labels.values()))
    if mode in ("swap", "repeat"):
        picked = rng.sample(labeled, min(args.n, len(labeled)))
        return [{"key": p, "pair_id": p, "resume_id": pair_docs[p][0], "posting_id": pair_docs[p][1]}
                for p in sorted(picked)]
    if mode == "ablate":
        posting_docs = c.read_documents(args.artifacts_dir, "postings")
        both2 = [p for p in labeled if all(lab[p] == 2 for lab in base_labels.values())]
        rng.shuffle(both2)
        texts = c.read_texts(args.processed_dir, "resumes", {pair_docs[p][0] for p in both2})
        items = []
        for p in both2:
            rid, pid = pair_docs[p]
            stripped, removed = strip_skills(texts[rid], posting_docs[pid]["skills"])
            if len(removed) < MIN_ABLATED:
                continue
            items.append({"key": p, "pair_id": p, "resume_id": rid, "posting_id": pid,
                          "removed": removed, "resume_override": stripped})
            if len(items) >= args.n:
                break
        return items
    # negative controls: no shared skill key and no shared title word
    resumes = c.read_documents(args.artifacts_dir, "resumes")
    postings = c.read_documents(args.artifacts_dir, "postings")
    pool = c.read_json(run.out_dir / "pool_postings.json")["ids"]
    r_ids = sorted(resumes)
    items, tries = [], 0
    while len(items) < args.n and tries < args.n * 200:
        tries += 1
        rid, pid = rng.choice(r_ids), rng.choice(pool)
        r, p = resumes[rid], postings[pid]
        if not r["skills"] or not p["skills"]:
            continue
        if jaccard(skill_keys(r["skills"]), skill_keys(p["skills"])) > 0:
            continue
        if title_tokens(r["title"]) & title_tokens(p["title"]):
            continue
        key = f"{rid}|{pid}"
        if any(it["key"] == key for it in items):
            continue
        items.append({"key": key, "pair_id": None, "resume_id": rid, "posting_id": pid})
    return items


def summarize(mode: str, rows: list[dict], original: dict[str, int] | None) -> dict:
    ok = [r for r in rows if r.get("status") == "ok"]
    dist = {str(x): sum(r["effective_label"] == x for r in ok) for x in (0, 1, 2)}
    out = {"n": len(rows), "ok": len(ok), "labels": dist}
    if mode in ("swap", "repeat") and original is not None:
        both = [(original[r["pair_id"]], r["effective_label"]) for r in ok if r["pair_id"] in original]
        if both:
            a, b = zip(*both)
            k = c.kappa(dict(enumerate(a)), dict(enumerate(b)))
            out.update({"agree_with_original": k["agree"], "kappa_with_original": k["kappa"],
                        "mean_shift": sum(y - x for x, y in both) / len(both)})
    if mode == "negative" and ok:
        out["false_positive_rate_label2"] = dist["2"] / len(ok)
        out["rate_label_at_least_1"] = (dist["1"] + dist["2"]) / len(ok)
    if mode == "ablate" and ok:
        out["still_2_rate"] = dist["2"] / len(ok)
        out["dropped_to_0_rate"] = dist["0"] / len(ok)
        out["mean_skills_removed"] = sum(len(r.get("removed", [])) for r in ok) / len(ok)
    return out


def ablation_vs_control(ablated: list[dict], control: list[dict]) -> dict:
    """Same items with and without the posting's skills: how often deleting them lowered the label."""
    a = {r["key"]: r["effective_label"] for r in ablated if r.get("status") == "ok"}
    b = {r["key"]: r["effective_label"] for r in control if r.get("status") == "ok"}
    keys = sorted(a.keys() & b.keys())
    if not keys:
        return {}
    base2 = [k for k in keys if b[k] == 2]
    return {"paired_n": len(keys),
            "control_2_rate": len(base2) / len(keys),
            "lowered_rate": sum(a[k] < b[k] for k in keys) / len(keys),
            "still_2_given_control_2": (sum(a[k] == 2 for k in base2) / len(base2)) if base2 else None,
            "mean_drop": sum(b[k] - a[k] for k in keys) / len(keys)}


def main(argv: list[str] | None = None, *, client_factory=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", default="all", help=f"all ({', '.join(MODES)}) or a comma list of {', '.join(ALL_MODES)}")
    ap.add_argument("--n", type=int, default=100, help="items per mode (default 100)")
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--artifacts-dir", type=Path, default=Path("data/pipeline_run_v7"))
    ap.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    ap.add_argument("--out-dir", type=Path, default=Path("eval/plus/probes/judge"))
    ap.add_argument("--models", default=",".join(defaults.DEFAULT_JUDGE_MODELS))
    ap.add_argument("--rubric-file", type=Path, default=None, help="rubric the judges use (default judge_v1.md)")
    ap.add_argument("--select-rubric-file", type=Path, default=None,
                    help="rubric whose earlier labels choose the items (default judge_v1.md, the base run's)")
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--env-file", default=".env")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    rubric = judges.load_rubric(args.rubric_file)
    run = c.EvalRun.load(args.base)
    rows_all = c.read_rows(c.judge_files(args.base))
    select_hash = judges.load_rubric(args.select_rubric_file).hash
    select_labels = {m: c.ok_labels(rows_all, model=m, rubric_hash=select_hash) for m in models}
    base_labels = {m: c.ok_labels(rows_all, model=m, rubric_hash=rubric.hash) for m in models}
    modes = parse_modes(args.mode)
    if any(not v for v in base_labels.values()) and {"swap", "repeat"} & set(modes):
        print(f"note: no earlier labels under {rubric.version}; swap and repeat are reported without the "
              "comparison with the original label", file=sys.stderr)
    plans = item_plans(modes, args, run, {m: v for m, v in select_labels.items() if v}, args.seed)
    calls = sum(len(items) for items in plans.values()) * len(models)
    print(f"plan: {', '.join(f'{m}={len(v)}' for m, v in plans.items())} items x {len(models)} models "
          f"= {calls} calls (before skipping finished items)")
    if args.dry_run:
        return 0
    if client_factory is None:
        c.require_user_run("judge_probes.py")
    needed = {it[k] for items in plans.values() for it in items for k in ("resume_id",)}
    r_texts = c.read_texts(args.processed_dir, "resumes", needed)
    p_texts = c.read_texts(args.processed_dir, "postings",
                           {it["posting_id"] for items in plans.values() for it in items})
    summary = {"rubric_hash": rubric.hash, "base": str(args.base), "modes": {}}
    for model in models:
        client = client_factory(model) if client_factory else c.make_llm(model, args.env_file)[0]
        asker = c.judge_asker(client, model)
        for mode, items in plans.items():
            def work(item: dict, mode: str = mode) -> dict:
                resume = item.get("resume_override") or r_texts[item["resume_id"]]
                user = c.judge_user_text(resume, p_texts[item["posting_id"]],
                                         posting_first=(mode == "swap"), max_chars=args.max_chars)
                verdict = asker.ask(rubric.text, user)
                return {"pair_id": item["pair_id"], "resume_id": item["resume_id"],
                        "posting_id": item["posting_id"], "model": model, "mode": mode,
                        "rubric_hash": rubric.hash, "label": verdict.label,
                        "seniority_mismatch": verdict.seniority_mismatch,
                        "effective_label": judges.effective_label(verdict),
                        "rationale": verdict.rationale, "removed": item.get("removed", [])}
            rows = c.run_resumable(items, work, out_path=args.out_dir / mode / f"{model}.jsonl",
                                   workers=args.workers, label=f"{mode}:{model}")
            summary["modes"].setdefault(mode, {})[model] = summarize(mode, rows, base_labels.get(model) or None)
            summary.setdefault("_rows", {}).setdefault(mode, {})[model] = rows
    rows_by = summary.pop("_rows", {})
    for model in models:  # paired ablation result when the control was judged under the same rubric
        abl, ctl = rows_by.get("ablate", {}).get(model), rows_by.get("ablate_base", {}).get(model)
        if abl and ctl:
            summary["modes"]["ablate"][model].update(ablation_vs_control(abl, ctl))
    c.write_json(args.out_dir / "summary.json", summary)
    print("| Mode | Model | ok/n | 0/1/2 | Key result |\n|---|---|---|---|---|")
    for mode, by_model in summary["modes"].items():
        for model, s in by_model.items():
            key = {"swap": f"agree {c.fmt(s.get('agree_with_original'))}, shift {c.fmt(s.get('mean_shift'))}",
                   "repeat": f"agree {c.fmt(s.get('agree_with_original'))}, kappa {c.fmt(s.get('kappa_with_original'))}",
                   "negative": f"label-2 rate {c.fmt(s.get('false_positive_rate_label2'))}",
                   "ablate": f"still-2 rate {c.fmt(s.get('still_2_rate'))}"
                             + (f", lowered vs control {c.fmt(s.get('lowered_rate'))}" if "lowered_rate" in s else ""),
                   "ablate_base": "control for ablate"}[mode]
            d = s["labels"]
            print(f"| {mode} | {model} | {s['ok']}/{s['n']} | {d['0']}/{d['1']}/{d['2']} | {key} |")
    print(f"\nwrote {args.out_dir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
