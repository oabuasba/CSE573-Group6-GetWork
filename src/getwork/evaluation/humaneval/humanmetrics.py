"""Ranking metrics of the three final systems on whole human-labeled queries."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from getwork.evaluation import agreement, metrics, scoring
from getwork.evaluation.humaneval import layout
from getwork.retrieval.inputs import DIRECTIONS, SYSTEM_IDS


def complete_queries(
    queries: Sequence[Mapping[str, object]], *labelings: Mapping[str, int]
) -> list[int]:
    """Indices of the queries whose whole pool is labeled in every labeling."""
    return [
        i
        for i, entry in enumerate(queries)
        if all(p in labels for labels in labelings for p in entry["pool"])  # type: ignore[attr-defined]
    ]


def _query_scores(
    entries: Sequence[Mapping[str, object]], labels: Mapping[str, int], *, name: str
) -> scoring.QueryScores:
    scores: dict[str, dict[str, dict[str, float]]] = {s: {} for s in SYSTEM_IDS}
    n_no_relevant = 0
    for entry in entries:
        missing = [p for p in entry["pool"] if p not in labels]  # type: ignore[attr-defined]
        if missing:
            raise ValueError(f"{name}: {len(missing)} pool pairs of {entry['query_id']} have no label")
        ideal = metrics.ideal_labels(labels[p] for p in entry["pool"])  # type: ignore[attr-defined]
        n_no_relevant += not any(ideal)
        for system in SYSTEM_IDS:
            ranked = [labels.get(p) for p in entry["top"][system]]  # type: ignore[index]
            scores[system][entry["query_id"]] = metrics.query_metrics(ranked, ideal)  # type: ignore[index]
    return scoring.QueryScores(scores=scores, n_missing=0, n_no_relevant=n_no_relevant)


def _group(
    name: str, per_direction: Mapping[str, list[Mapping[str, object]]],
    labels: Mapping[str, int], *, n_boot: int, n_perm: int, seed: int,
) -> dict:  # fmt: skip
    group: dict = {
        "labels": name, "queries": "human", "n_boot": n_boot, "n_perm": n_perm, "seed": seed,
        "allow_missing": False, "n_missing": 0, "n_no_relevant": {}, "directions": {},
    }  # fmt: skip
    for direction, entries in per_direction.items():
        scores = _query_scores(entries, labels, name=name)
        group["n_no_relevant"][direction] = scores.n_no_relevant
        group["directions"][direction] = scoring.aggregate_group(
            scores, n_boot=n_boot, n_perm=n_perm, seed=seed
        )
    return group


def metrics_groups(
    queries: Sequence[Mapping[str, object]],
    indices: Sequence[int],
    label_sets: Mapping[str, Mapping[str, int]],
    *,
    n_boot: int,
    n_perm: int,
    seed: int,
) -> dict:
    per_direction = {
        d: [queries[i] for i in indices if queries[i]["direction"] == d] for d in DIRECTIONS
    }
    per_direction = {d: entries for d, entries in per_direction.items() if entries}
    groups = {
        f"{name}@human": _group(
            name, per_direction, labels, n_boot=n_boot, n_perm=n_perm, seed=seed
        )
        for name, labels in label_sets.items()
    }
    return {"schema": layout.SCHEMA, "groups": groups}


def tau_for(metrics: Mapping, judge_name: str, authors: Sequence[str]) -> dict | None:
    groups = metrics["groups"]
    wanted = [f"{judge_name}@human", *(f"{a}@human" for a in authors)]
    if any(key not in groups for key in wanted):
        return None
    renamed = {"judge@human": groups[wanted[0]], **{k: groups[k] for k in wanted[1:]}}
    return agreement.tau_blocks({"groups": renamed}, list(authors))
