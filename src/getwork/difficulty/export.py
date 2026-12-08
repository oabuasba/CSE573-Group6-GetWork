"""CSV export of the ratings and the seeded per-cluster sample the authors spot-check."""

from __future__ import annotations

import random
from pathlib import Path

from getwork import fileio, paths
from getwork.difficulty import store
from getwork.difficulty.store import Rating, RatingsFile

RATINGS_CSV: str = "skill_difficulty.csv"
SPOTCHECK_CSV: str = "spotcheck.csv"
RATINGS_COLUMNS: list[str] = ["skill", "cluster_id", "cluster", "difficulty", "batch_id"]
SPOTCHECK_COLUMNS: list[str] = ["cluster_id", "cluster", "skill", "difficulty",
                                "agree_author_1", "agree_author_2", "note"]
DEFAULT_PER_CLUSTER: int = 5
DEFAULT_SEED: int = 0
NOISE_SEED_KEY = "noise"
EMPTY_ANSWERS = ("", "", "")


def _rated_groups(data: RatingsFile) -> list[list[Rating]]:
    groups: dict[int | None, list[Rating]] = {}
    for r in data.ratings:
        if r.difficulty is not None:
            groups.setdefault(r.cluster_id, []).append(r)
    return list(groups.values())


def spotcheck_sample(data: RatingsFile, *, per_cluster: int, seed: int) -> list[Rating]:
    """Up to per_cluster rated skills per cluster, clusters in first-appearance order, file order
    inside a cluster; each cluster has its own seeded RNG, so one cluster's sample does not depend
    on another's size. ValueError when per_cluster < 1."""
    if per_cluster < 1:
        raise ValueError(f"per_cluster must be at least 1, got {per_cluster}")
    sample: list[Rating] = []
    for group in _rated_groups(data):
        cluster_id = group[0].cluster_id
        key = cluster_id if cluster_id is not None else NOISE_SEED_KEY
        rng = random.Random(f"{seed}:{key}")
        picked = sorted(rng.sample(range(len(group)), min(per_cluster, len(group))))
        sample.extend(group[i] for i in picked)
    return sample


def _blank_if_none(value: object) -> object:
    return "" if value is None else value


def _ratings_rows(data: RatingsFile) -> list[list[object]]:
    return [
        [r.skill, _blank_if_none(r.cluster_id), r.cluster, _blank_if_none(r.difficulty), r.batch_id]
        for r in data.ratings
    ]


def _spotcheck_rows(sample: list[Rating]) -> list[list[object]]:
    return [
        [_blank_if_none(r.cluster_id), r.cluster, r.skill, r.difficulty, *EMPTY_ANSWERS]
        for r in sample
    ]


def _read(root: Path) -> RatingsFile:
    path = paths.difficulty_dir(root) / store.RATINGS_FILE
    try:
        return store.read_ratings(path)
    except FileNotFoundError:
        raise ValueError(f"no ratings file at {path}; run skill-difficulty rate first") from None


def export_files(root: Path, *, per_cluster: int = DEFAULT_PER_CLUSTER, seed: int = DEFAULT_SEED,
                 force: bool = False) -> dict:
    """Write RATINGS_CSV and SPOTCHECK_CSV next to the ratings file. ValueError when there is no
    ratings file, or when spotcheck.csv exists (it may hold answers) and not force; nothing is
    written in either case."""
    data = _read(root)
    out = paths.difficulty_dir(root)
    spot = out / SPOTCHECK_CSV
    if spot.exists() and not force:
        raise ValueError(f"{spot} already exists and may hold your answers; "
                         "pass --force to replace it")
    sample = spotcheck_sample(data, per_cluster=per_cluster, seed=seed)
    ratings_csv = out / RATINGS_CSV
    fileio.write_csv_atomic(ratings_csv, RATINGS_COLUMNS, _ratings_rows(data))
    fileio.write_csv_atomic(spot, SPOTCHECK_COLUMNS, _spotcheck_rows(sample))
    return {
        "ratings_csv": str(ratings_csv),
        "spotcheck_csv": str(spot),
        "n_ratings": len(data.ratings),
        "n_sample": len(sample),
    }
