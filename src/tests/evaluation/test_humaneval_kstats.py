from __future__ import annotations

import numpy as np
import pytest

from getwork.evaluation import agreement, stats
from getwork.evaluation.humaneval import kstats

pytestmark = pytest.mark.usefixtures("offline")

COMPARE_KEYS = {"n", "pct_agree", "kappa", "kappa_ci", "kappa_quadratic", "confusion"}


def _noisy_pair(n: int, seed: int, flip_share: float) -> tuple[list[int], list[int]]:
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 3, size=n)
    b = np.where(rng.random(n) < flip_share, rng.integers(0, 3, size=n), a)
    return a.tolist(), b.tolist()


def test_kappa_matches_stats() -> None:
    rng = np.random.default_rng(1)
    for _ in range(200):
        n = int(rng.integers(5, 60))
        a, b = rng.integers(0, 3, size=n).tolist(), rng.integers(0, 3, size=n).tolist()
        matrix = kstats.confusion(a, b)
        for quadratic, weights in ((False, None), (True, "quadratic")):
            expected = stats.cohen_kappa(a, b, weights=weights)
            got = kstats.kappa(matrix, quadratic=quadratic)
            if expected is None:
                assert got is None
            else:
                assert got == pytest.approx(expected, abs=1e-12)
    with pytest.raises(ValueError):
        kstats.confusion([0, 3], [0, 1])
    with pytest.raises(ValueError):
        kstats.confusion([0, 1], [0])


def test_kappa_none_cases() -> None:
    assert kstats.kappa(np.zeros((3, 3))) is None
    assert kstats.kappa(kstats.confusion([1, 1, 1], [1, 1, 1])) is None
    assert kstats.kappa(kstats.confusion([2, 2, 2, 2], [2, 2, 2, 2])) is None


def _item_level_interval(a: list[int], b: list[int], *, draws: int, seed: int) -> tuple[float, float]:
    picks = np.random.default_rng(seed).integers(0, len(a), size=(draws, len(a)))
    values = [
        stats.cohen_kappa([a[i] for i in pick], [b[i] for i in pick]) for pick in picks
    ]
    low, high = np.percentile([v for v in values if v is not None], [2.5, 97.5])
    return float(low), float(high)


def test_bootstrap_ci_clusters() -> None:
    a, b = _noisy_pair(120, seed=3, flip_share=0.3)
    clusters = [i // 10 for i in range(120)]
    first = kstats.bootstrap_ci(a, b, clusters, draws=500, seed=7)
    assert first == kstats.bootstrap_ci(a, b, clusters, draws=500, seed=7)
    assert first != kstats.bootstrap_ci(a, b, clusters, draws=500, seed=8)
    point = kstats.kappa(kstats.confusion(a, b))
    assert 0.45 < point < 0.75
    assert first is not None and first[0] <= point <= first[1]

    small_a, small_b = a[:30], b[:30]
    singles = kstats.bootstrap_ci(small_a, small_b, list(range(30)), draws=300, seed=5)
    assert singles == pytest.approx(
        _item_level_interval(small_a, small_b, draws=300, seed=5), abs=1e-12
    )

    two_a, two_b = [0, 1, 2, 0, 1, 2, 0, 1], [0, 1, 2, 1, 1, 0, 2, 1]
    two_clusters = [0, 0, 0, 0, 1, 1, 1, 1]
    allowed = [
        kstats.kappa(kstats.confusion(two_a, two_b)),
        kstats.kappa(kstats.confusion(two_a[:4] * 2, two_b[:4] * 2)),
        kstats.kappa(kstats.confusion(two_a[4:] * 2, two_b[4:] * 2)),
    ]
    low, high = kstats.bootstrap_ci(two_a, two_b, two_clusters, draws=5000, seed=1)
    for bound in (low, high):
        assert any(bound == pytest.approx(k, abs=1e-9) for k in allowed)

    assert kstats.bootstrap_ci([1] * 20, [1] * 20, [i % 4 for i in range(20)], draws=100, seed=0) is None
    assert kstats.bootstrap_ci(a, b, [0] * 120, draws=100, seed=0) is None


def test_compare_keys() -> None:
    a = {"p1": 0, "p2": 1, "p3": 2, "p4": 1, "p5": 0, "p6": 2}
    b = {"p1": 0, "p2": 1, "p3": 1, "p4": 1, "p5": 2, "p6": 2, "p7": 0}
    clusters = {p: int(p[1]) % 3 for p in a}
    plain = kstats.compare(a, b, clusters=clusters)
    assert set(plain) == COMPARE_KEYS and plain["kappa_ci"] is None and plain["n"] == 6
    expected = agreement.agreement_stats(a, b)
    assert all(plain[key] == expected[key] for key in expected)
    with_ci = kstats.compare(a, b, clusters=clusters, draws=200, seed=2)
    assert len(with_ci["kappa_ci"]) == 2
    empty = kstats.compare({"x": 0}, {"y": 1}, clusters={}, draws=50)
    assert set(empty) == COMPARE_KEYS
    assert empty["n"] == 0 and empty["kappa"] is None and empty["kappa_ci"] is None
