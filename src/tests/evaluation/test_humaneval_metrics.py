from __future__ import annotations

import math

import pytest

from getwork.evaluation import agreement
from getwork.evaluation.humaneval import humanmetrics

R2P, P2R = "resume_to_posting", "posting_to_resume"
N_BOOT, N_PERM = 200, 200


def _dcg(labels: list[int]) -> float:
    return sum(x / math.log2(i + 2) for i, x in enumerate(labels))


def _ndcg(ranked: list[int], pool: list[int]) -> float:
    return _dcg(ranked) / _dcg(sorted(pool, reverse=True))


def _entry(direction: str, qid: str, labels: dict[str, int], tops: dict[str, list[str]]) -> dict:
    return {"direction": direction, "query_id": qid, "end": 0, "pool": sorted(labels), "top": tops}


# Query a1: pool labels [2, 2, 1, 1, 1, 1]; B1+ ranks [2, 1, 1, 1, 1].
# DCG  = 2 + 1/log2(3) + 1/2 + 1/log2(5) + 1/log2(6) = 3.9485
# IDCG = 2 + 2/log2(3) + 1/2 + 1/log2(5) + 1/log2(6) + 1/log2(7) = 4.9357
# nDCG@10 = 0.8000 to four decimals.
A1_LABELS = {"a1p1": 2, "a1p2": 2, "a1p3": 1, "a1p4": 1, "a1p5": 1, "a1p6": 1}
A1_TOP = {
    "B1+": ["a1p1", "a1p3", "a1p4", "a1p5", "a1p6"],
    "B2": ["a1p1", "a1p2", "a1p3", "a1p4", "a1p5"],
    "Full": ["a1p3", "a1p4", "a1p5", "a1p6", "a1p1"],
}
A2_LABELS = {"a2p1": 2, "a2p2": 0, "a2p3": 1, "a2p4": 0, "a2p5": 1}
A2_TOP = {
    "B1+": ["a2p2", "a2p4", "a2p3"],
    "B2": ["a2p1", "a2p3", "a2p2"],
    "Full": ["a2p1", "a2p5", "a2p3"],
}
B_LABELS = {"b1p1": 1, "b1p2": 2, "b1p3": 0, "b1p4": 1, "b1p5": 0}
B_TOP = {
    "B1+": ["b1p3", "b1p1", "b1p2"],
    "B2": ["b1p2", "b1p1", "b1p4"],
    "Full": ["b1p2", "b1p4", "b1p3"],
}
C_LABELS = {"b2p1": 0, "b2p2": 1, "b2p3": 2, "b2p4": 2, "b2p5": 0}
C_TOP = {
    "B1+": ["b2p1", "b2p2", "b2p3"],
    "B2": ["b2p3", "b2p4", "b2p2"],
    "Full": ["b2p4", "b2p3", "b2p1"],
}
KEY = [
    _entry(R2P, "a1", A1_LABELS, A1_TOP),
    _entry(R2P, "a2", A2_LABELS, A2_TOP),
    _entry(P2R, "b1", B_LABELS, B_TOP),
    _entry(P2R, "b2", C_LABELS, C_TOP),
]
LABELS = {**A1_LABELS, **A2_LABELS, **B_LABELS, **C_LABELS}


def _flipped(labels: dict[str, int]) -> dict[str, int]:
    return {p: 2 - v for p, v in labels.items()}


def _groups(label_sets: dict) -> dict:
    return humanmetrics.metrics_groups(
        KEY, [0, 1, 2, 3], label_sets, n_boot=N_BOOT, n_perm=N_PERM, seed=0
    )


def test_complete_queries() -> None:
    assert humanmetrics.complete_queries(KEY, LABELS) == [0, 1, 2, 3]
    missing_one = {p: v for p, v in LABELS.items() if p != "a2p5"}
    assert humanmetrics.complete_queries(KEY, missing_one) == [0, 2, 3]
    other = {p: v for p, v in LABELS.items() if p != "b2p1"}
    assert humanmetrics.complete_queries(KEY, missing_one, other) == [0, 2]
    assert humanmetrics.complete_queries(KEY, {}) == []


def test_metrics_groups_hand_checked() -> None:
    result = _groups({"omar": LABELS})
    group = result["groups"]["omar@human"]
    assert (group["labels"], group["queries"], result["schema"]) == ("omar", "human", 1)
    assert group["allow_missing"] is False and group["n_missing"] == 0
    assert group["n_no_relevant"] == {R2P: 0, P2R: 0}
    direction = group["directions"][R2P]
    assert direction["n_queries"] == 2

    a1 = {s: _ndcg([LABELS[p] for p in top], list(A1_LABELS.values())) for s, top in A1_TOP.items()}
    a2 = {s: _ndcg([LABELS[p] for p in top], list(A2_LABELS.values())) for s, top in A2_TOP.items()}
    assert round(a1["B1+"], 4) == 0.8
    means = {s: (a1[s] + a2[s]) / 2 for s in a1}
    for system, expected in means.items():
        assert direction["systems"][system]["nDCG@10"]["mean"] == pytest.approx(expected)
    gaps = direction["gaps"]
    assert gaps["B2-B1+"]["nDCG@10"]["diff"] == pytest.approx(means["B2"] - means["B1+"])
    assert gaps["Full-B2"]["nDCG@10"]["diff"] == pytest.approx(means["Full"] - means["B2"])
    assert gaps["Full-B1+"]["nDCG@10"]["diff"] == pytest.approx(means["Full"] - means["B1+"])

    with pytest.raises(ValueError, match="no label"):
        _groups({"omar": {p: v for p, v in LABELS.items() if p != "b2p5"}})


def test_tau_for() -> None:
    sets = {"rule": LABELS, "omar": LABELS, "kim": _flipped(LABELS)}
    metrics = _groups(sets)
    tau = humanmetrics.tau_for(metrics, "rule", ["omar", "kim"])
    expected = agreement.tau_blocks(
        {"groups": {"judge@human": metrics["groups"]["rule@human"],
                    "omar@human": metrics["groups"]["omar@human"],
                    "kim@human": metrics["groups"]["kim@human"]}},
        ["omar", "kim"],
    )  # fmt: skip
    assert tau == expected
    assert tau["nDCG@10"][R2P]["judge-vs-omar"] == 1.0
    assert tau["nDCG@10"][P2R]["judge-vs-omar"] == 1.0
    assert humanmetrics.tau_for(metrics, "missing", ["omar", "kim"]) is None


def test_system_ids_are_cc6() -> None:
    renamed = [{**e, "systems": {"B1+": "x", "B2": "y", "Full": "z"}} for e in KEY]
    result = humanmetrics.metrics_groups(
        renamed, [0, 1], {"omar": LABELS}, n_boot=N_BOOT, n_perm=N_PERM, seed=0
    )
    systems = result["groups"]["omar@human"]["directions"][R2P]["systems"]
    assert sorted(systems) == ["B1+", "B2", "Full"]
    assert list(result["groups"]["omar@human"]["directions"]) == [R2P]
