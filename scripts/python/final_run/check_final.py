"""Readiness check of eval/final and its comparison with the confirmation run.

Offline and read-only. Exit 0 when the folder is complete and every pooled pair has a paid label,
1 with one "problem: ..." line each otherwise.

  uv run python scripts/python/final_run/check_final.py [--final-dir eval/final]
      [--label-store eval/plus/labels] [--compare eval/plus/experiments/confirm_test/results.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval_plus"))
import experiment  # noqa: E402

REQUIRED_FILES = ("run.json", "sets.json", "pool_postings.json", "rubric_frozen.json", "job.json",
                  "results.json", "topk.json")
DIRECTIONS = {"resume_to_posting": "resumes", "posting_to_resume": "postings"}
SYSTEMS = ("B1+", "B2", "Full")
CONFIRM_NAMES = {"B1+": "B1+", "B2": "B2 record", "Full": "Chosen"}
METRICS = ("nDCG@10", "P@10", "MRR")
TOP_K = 10
SAME_QUERIES_NOTE = "queries are the same; the corpus, taxonomy and candidate set are not"


def _read(final_dir: Path, name: str) -> dict:
    return json.loads((final_dir / name).read_text(encoding="utf-8"))


def _topk_problems(topk: Mapping, test_stage: Mapping) -> list[str]:
    found = []
    for direction, side in DIRECTIONS.items():
        systems = topk.get(direction, {})
        if sorted(systems) != sorted(SYSTEMS):
            found.append(f"{direction}: topk.json holds systems {sorted(systems)}, need {sorted(SYSTEMS)}")
            continue
        pinned = set(test_stage[side])
        for system, per_query in systems.items():
            if set(per_query) != pinned:
                found.append(f"{direction} {system}: queries differ from the pinned test queries "
                             f"of sets.json ({len(set(per_query) ^ pinned)} not matching)")
            bad = [q for q, ids in per_query.items() if len(ids) != TOP_K or len(set(ids)) != TOP_K]
            if bad:
                found.append(f"{direction} {system}: {len(bad)} queries without {TOP_K} distinct pair ids")
    return found


def _unlabeled_problems(results: Mapping) -> list[str]:
    found = []
    for direction in DIRECTIONS:
        count = results.get("directions", {}).get(direction, {}).get("unlabeled_pairs")
        if count != 0:
            found.append(f"{direction}: unlabeled_pairs is {count}, not 0 (re-run eval to retry)")
    return found


def _label_problems(final_dir: Path, label_store: Path, topk: Mapping, rubric_hash: str) -> list[str]:
    judges = experiment.job_judges(_read(final_dir, "job.json"))
    labels, per_model = experiment.gather_labels(rubric_hash, label_store, judges)
    pooled = {pair for per_system in topk.values() for per_query in per_system.values()
              for ids in per_query.values() for pair in ids}
    without = pooled - set(labels)
    if not without:
        return []
    lacking = {model: len(pooled - set(per_model[model])) for _, model, _ in judges}
    model = max(lacking, key=lacking.get)
    return [f"{len(without)} pooled pairs have no ok label of both judges under {rubric_hash}; "
            f"{model} lacks {lacking[model]} (re-run eval)"]


def problems(final_dir: Path, label_store: Path) -> list[str]:
    missing = [f"missing file: {name}" for name in REQUIRED_FILES if not (final_dir / name).is_file()]
    if missing:
        return missing
    run, results, topk, sets = (_read(final_dir, n) for n in ("run.json", "results.json", "topk.json", "sets.json"))
    found = []
    if results.get("rubric_hash") != run["rubric_hash"]:
        found.append(f"rubric hash mismatch: results.json {results.get('rubric_hash')} "
                     f"vs run.json {run['rubric_hash']}")
    found += _topk_problems(topk, sets["stages"]["test"])
    found += _unlabeled_problems(results)
    return found + _label_problems(final_dir, label_store, topk, run["rubric_hash"])


def _row(label: str, scores: Mapping | None) -> str:
    cells = [f"{scores[m]:.3f}" if scores else "n/a" for m in METRICS]
    return f"{label:<26}" + "".join(f"{cell:>9}" for cell in cells)


def comparison(final_dir: Path, confirm_results: Path | None) -> list[str]:
    final = _read(final_dir, "results.json")["directions"]["both"]["systems"]
    confirm = None
    if confirm_results is not None and confirm_results.is_file():
        confirm = json.loads(confirm_results.read_text(encoding="utf-8"))["directions"]["both"]["systems"]
    lines = [f"{'system':<26}" + "".join(f"{m:>9}" for m in METRICS)]
    for system in SYSTEMS:
        lines.append(_row(system, final[system]))
        if confirm is not None:
            lines.append(_row(f"  confirmation {CONFIRM_NAMES[system]}", confirm.get(CONFIRM_NAMES[system])))
    return [*lines, SAME_QUERIES_NOTE]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--final-dir", type=Path, default=Path("eval/final"))
    parser.add_argument("--label-store", type=Path, default=Path("eval/plus/labels"))
    parser.add_argument("--compare", type=Path,
                        default=Path("eval/plus/experiments/confirm_test/results.json"))
    args = parser.parse_args(argv)
    found = problems(args.final_dir, args.label_store)
    if found:
        print("\n".join(f"problem: {text}" for text in found))
        return 1
    print("\n".join(comparison(args.final_dir, args.compare)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
