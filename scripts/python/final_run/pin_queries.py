"""Pin the 60 test queries of the confirmation run onto the final tree and write eval/final.

Offline. The queries, the posting pool and the frozen rubric are copied, never re-drawn: an id that
is missing from the new tree is an error, nothing is substituted. Run from the repository root:

  uv run python scripts/python/final_run/pin_queries.py --tree artifacts_trial/v8
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from getwork import fileio
from getwork.evaluation import judges, loading, sampling

SOURCES = ("resumes", "postings")
STAGES = ("dev", "test", "human")
SUMMARY_FORMAT = "ser_v1+summary"
RECORD_ORDER = "record"
STAMP_KEYS = ("alias_table_version", "taxonomy_version", "serialization_version", "b2_order",
              "level_bands")
MAX_MISSING_SHOWN = 5
OUTPUT_FILES = ("pool_postings.json", "sets.json", "rubric_frozen.json", "job.json", "run.json")
SYSTEMS = {"B1+": "B1+", "B2": "B2 (record order)", "Full": "Full (summary format)"}
JUDGES = [
    {"id": "judge-a", "model": "gemma4-31b-it", "family": "google"},
    {"id": "judge-c", "model": "granite41-30b", "family": "ibm"},
]
BUILD_HINT = "run final_run.sh tree"


def _documents_dir(tree: Path, source: str) -> Path:
    return tree / "documents" / source


def tree_ids(tree: Path) -> tuple[list[str], list[str]]:
    found = []
    for source in SOURCES:
        path = _documents_dir(tree, source) / f"{source}_documents.jsonl"
        if not path.is_file():
            raise FileNotFoundError(f"documents file not found: {path} ({BUILD_HINT})")
        with open(path, encoding="utf-8") as f:
            found.append(sorted(json.loads(line)["id"] for line in f if line.strip()))
    return found[0], found[1]


def _read_summary(tree: Path, source: str) -> dict:
    path = _documents_dir(tree, source) / f"{source}_documents_summary.json"
    if not path.is_file():
        raise FileNotFoundError(f"documents summary not found: {path} ({BUILD_HINT})")
    return fileio.read_json(path)


def tree_stamps(tree: Path) -> dict:
    resumes, postings = (_read_summary(tree, source) for source in SOURCES)
    differing = [k for k in STAMP_KEYS if resumes.get(k) != postings.get(k)]
    if differing:
        raise ValueError(f"{tree}: resumes and postings summaries differ in {differing}")
    found = (resumes.get("serialization_version"), resumes.get("b2_order"))
    if found != (SUMMARY_FORMAT, RECORD_ORDER):
        raise ValueError(
            f"{tree} has serialization_version={found[0]!r}, b2_order={found[1]!r}; "
            f"the final run needs {SUMMARY_FORMAT!r} and {RECORD_ORDER!r} ({BUILD_HINT})")
    stamps = {k: resumes[k] for k in STAMP_KEYS}
    return {**stamps, "n_resumes": resumes["n_documents"], "n_postings": postings["n_documents"]}


def check_pins(sets: Mapping, pool: Sequence[str], resume_ids: Sequence[str],
               posting_ids: Sequence[str]) -> None:
    corpus = {"resumes": set(resume_ids), "postings": set(posting_ids)}
    lines = []
    for stage in STAGES:
        for side in SOURCES:
            missing = [i for i in sets["stages"][stage][side] if i not in corpus[side]]
            if missing:
                lines.append(f"{stage} {side}: {len(missing)} missing, first {missing[:MAX_MISSING_SHOWN]}")
    missing_pool = [i for i in pool if i not in corpus["postings"]]
    if missing_pool:
        lines.append(f"pool postings: {len(missing_pool)} missing, first {missing_pool[:MAX_MISSING_SHOWN]}")
    if lines:
        raise ValueError("pinned ids are absent from the tree (nothing is substituted): " + "; ".join(lines))


def fresh_draw_diff(sets: Mapping, pool: Sequence[str], resume_labels: Mapping[str, str | None],
                    posting_ids: Sequence[str]) -> dict:
    sizes = {stage: {side: len(sets["stages"][stage][side]) for side in SOURCES} for stage in STAGES}
    params = sampling.SampleParams(
        seed=sets["seed"], pool_cap=sets["pool_cap"],
        dev_resumes=sizes["dev"]["resumes"], dev_postings=sizes["dev"]["postings"],
        test_resumes=sizes["test"]["resumes"], test_postings=sizes["test"]["postings"],
        human_resumes=sizes["human"]["resumes"], human_postings=sizes["human"]["postings"])
    fresh = sampling.build_sets(resume_labels=resume_labels, posting_ids=posting_ids, params=params)
    stages = {
        stage: {side: {"same": len(set(sets["stages"][stage][side]) & set(fresh["stages"][stage][side])),
                       "of": sizes[stage][side]} for side in SOURCES}
        for stage in STAGES}
    return {"pool_equal": fresh["pool"] == sorted(pool), "stages": stages}


def final_job(name: str, tree: Path) -> dict:
    return {
        "name": name,
        "description": "Final run: B1+, B2 (record order) and Full (summary format) of one tree "
                       "on the pinned test queries, frozen judge_v1 rubric, judges gemma and granite.",
        "queries": "test",
        "reference": "B2",
        "judges": JUDGES,
        "systems": {name_: {"tree": str(tree), "system": name_} for name_ in SYSTEMS},
    }


def _recount(sets: Mapping, *, labels: Mapping[str, str | None], posting_ids: Sequence[str],
             pool: Sequence[str], source: Path) -> dict:
    labeled = sum(1 for label in labels.values() if label)
    return {**sets, "n_resumes_total": len(labels), "n_resumes_labeled": labeled,
            "n_resumes_unlabeled": len(labels) - labeled, "n_postings_total": len(posting_ids),
            "n_pool": len(pool), "pinned_from": str(source)}


def _read_source(source: Path) -> tuple[dict, list[str], dict]:
    sets = fileio.read_json(_required(source / "sets.json"))
    pool = fileio.read_json(_required(source / "pool_postings.json"))["ids"]
    frozen = fileio.read_json(_required(source / "rubric_frozen.json"))
    return sets, pool, frozen


def _required(path: Path) -> Path:
    if not path.is_file():
        raise FileNotFoundError(f"file not found: {path}")
    return path


def _plan(args: argparse.Namespace) -> dict[str, object]:
    sets, pool, frozen = _read_source(args.source)
    shipped = judges.load_rubric().hash
    if frozen["rubric_hash"] != shipped:
        raise ValueError(f"frozen rubric hash {frozen['rubric_hash']} differs from the shipped "
                         f"judge_v1 {shipped}: the final run uses the frozen judge_v1")
    stamps = tree_stamps(args.tree)
    resume_ids, posting_ids = tree_ids(args.tree)
    check_pins(sets, pool, resume_ids, posting_ids)
    labels = loading.read_first_labels(args.processed_dir, resume_ids)
    existing = [name for name in OUTPUT_FILES if (args.out / name).exists()]
    if existing:
        raise ValueError(f"{args.out / existing[0]} already exists; there is no --force")
    diff = fresh_draw_diff(sets, pool, labels, posting_ids)
    run = {"schema": 1, "seed": sets["seed"], "tree": str(args.tree),
           "queries_from": str(args.source), "rubric_version": frozen["rubric_version"],
           "rubric_hash": shipped, "judges": [j["model"] for j in JUDGES], "systems": SYSTEMS,
           "tree_stamps": stamps, "fresh_draw": diff}
    return {
        "pool_postings.json": {"ids": list(pool)},
        "sets.json": _recount(sets, labels=labels, posting_ids=posting_ids, pool=pool,
                              source=args.source),
        "rubric_frozen.json": frozen,
        "job.json": final_job(args.out.name, args.tree),
        "run.json": run,
    }


def _print_summary(plan: Mapping[str, object], out: Path) -> None:
    diff = plan["run.json"]["fresh_draw"]
    for stage, sides in diff["stages"].items():
        for side, counts in sides.items():
            print(f"{stage} {side}: {counts['same']} of {counts['of']} would survive a fresh "
                  f"draw; all {counts['of']} are pinned")
    print(f"wrote {out}; next: final_run.sh eval-plan")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--from", dest="source", type=Path, default=Path("eval/preliminary_results"))
    parser.add_argument("--out", type=Path, default=Path("eval/final"))
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args(argv)
    try:
        plan = _plan(args)
    except (FileNotFoundError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for name in OUTPUT_FILES:
        fileio.write_json_atomic(args.out / name, plan[name])
    _print_summary(plan, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
