"""Cohen's kappa on 3x3 confusion matrices and its query-cluster bootstrap."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

from getwork.evaluation import agreement

N_LABELS = len(agreement.CATEGORIES)
MIN_DEFINED_SHARE = 0.9
INTERVAL_PERCENTILES = (2.5, 97.5)
MIN_CHANCE_DISAGREEMENT = 1e-12


def confusion(a: Sequence[int], b: Sequence[int]) -> np.ndarray:
    """Rows are a's labels, columns are b's."""
    if len(a) != len(b):
        raise ValueError(f"raters have different lengths: {len(a)} and {len(b)}")
    xs, ys = np.asarray(a, dtype=int), np.asarray(b, dtype=int)
    if len(xs) and (xs.min() < 0 or xs.max() >= N_LABELS or ys.min() < 0 or ys.max() >= N_LABELS):
        raise ValueError("labels must be 0, 1 or 2")
    matrix = np.zeros((N_LABELS, N_LABELS))
    np.add.at(matrix, (xs, ys), 1)
    return matrix


def _loss_matrix(*, quadratic: bool) -> np.ndarray:
    if not quadratic:
        return 1 - np.eye(N_LABELS)
    index = np.arange(N_LABELS)
    return ((index[:, None] - index[None, :]) / (N_LABELS - 1)) ** 2


def kappa(matrix: np.ndarray, *, quadratic: bool = False) -> float | None:
    total = matrix.sum()
    if total == 0:
        return None
    observed = matrix / total
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0))
    loss = _loss_matrix(quadratic=quadratic)
    chance = (loss * expected).sum()
    if chance < MIN_CHANCE_DISAGREEMENT:
        return None
    return float(1 - (loss * observed).sum() / chance)


def _cluster_matrices(
    a: Sequence[int], b: Sequence[int], clusters: Sequence[int]
) -> np.ndarray:
    index = {cluster: i for i, cluster in enumerate(dict.fromkeys(clusters))}
    per_cluster = np.zeros((len(index), N_LABELS, N_LABELS))
    rows = np.fromiter((index[c] for c in clusters), dtype=int, count=len(clusters))
    np.add.at(per_cluster, (rows, np.asarray(a, dtype=int), np.asarray(b, dtype=int)), 1)
    return per_cluster


def bootstrap_ci(
    a: Sequence[int], b: Sequence[int], clusters: Sequence[int], *, draws: int, seed: int
) -> tuple[float, float] | None:
    """Percentile 95% interval of unweighted kappa, resampling whole clusters."""
    if not (len(a) == len(b) == len(clusters)):
        raise ValueError("a, b and clusters must have the same length")
    per_cluster = _cluster_matrices(a, b, clusters)
    n_clusters = len(per_cluster)
    if n_clusters < 2 or draws <= 0:
        return None
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, n_clusters, size=(draws, n_clusters))
    sums = per_cluster[picks].sum(axis=1)
    values = [k for k in (kappa(m) for m in sums) if k is not None]
    if len(values) < MIN_DEFINED_SHARE * draws:
        return None
    low, high = np.percentile(values, INTERVAL_PERCENTILES)
    return float(low), float(high)


def compare(
    a: Mapping[str, int],
    b: Mapping[str, int],
    *,
    clusters: Mapping[str, int],
    draws: int = 0,
    seed: int = 0,
) -> dict:
    stats = agreement.agreement_stats(a, b)
    shared = sorted(set(a) & set(b))
    interval = None
    if draws > 0 and shared:
        interval = bootstrap_ci(
            [a[p] for p in shared], [b[p] for p in shared], [clusters[p] for p in shared],
            draws=draws, seed=seed,
        )  # fmt: skip
    return {
        "n": stats["n"],
        "pct_agree": stats["pct_agree"],
        "kappa": stats["kappa"],
        "kappa_ci": None if interval is None else list(interval),
        "kappa_quadratic": stats["kappa_quadratic"],
        "confusion": stats["confusion"],
    }
