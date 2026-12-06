from __future__ import annotations

from collections.abc import Mapping

import pytest

from getwork.evaluation import agreement
from getwork.evaluation.humaneval import fallback, kstats

pytestmark = pytest.mark.usefixtures("offline")

PAIRS = [f"p{i:02d}" for i in range(30)]
CLUSTERS = {p: i // 5 for i, p in enumerate(PAIRS)}
BASE = [i % 3 for i in range(30)]


def _labels(values: list[int]) -> dict[str, int]:
    return dict(zip(PAIRS, values))


def _perturb(values: list[int], every: int, shift: int = 1) -> list[int]:
    return [(v + shift) % 3 if i % every == 0 else v for i, v in enumerate(values)]


def _kappa(a: Mapping[str, int], b: Mapping[str, int]) -> float | None:
    return kstats.compare(a, b, clusters=CLUSTERS)["kappa"]


def _run(gemma: dict, granite: dict, authors: dict) -> dict:
    names = list(authors)
    combined = {p: min(gemma[p], granite[p]) for p in PAIRS}
    block = kstats.compare(authors[names[0]], authors[names[1]], clusters=CLUSTERS)
    return fallback.rule_fallback(
        members=("gemma", "granite"), judges={"gemma": gemma, "granite": granite},
        combined=combined, authors=authors, common=PAIRS, author_block=block, clusters=CLUSTERS,
    )  # fmt: skip


def test_rule_fallback_numbers() -> None:
    gemma, granite = _labels(_perturb(BASE, 6)), _labels(_perturb(BASE, 4, 2))
    authors = {"a": _labels(BASE), "b": _labels(_perturb(BASE, 5))}
    result = _run(gemma, granite, authors)
    four = [_kappa(j, a) for j in (gemma, granite) for a in authors.values()]
    assert result["human_judge_kappa"] == pytest.approx(sum(four) / 4)
    assert result["author_kappa"] == _kappa(authors["a"], authors["b"])
    combined = {p: min(gemma[p], granite[p]) for p in PAIRS}
    final = (_kappa(combined, authors["a"]) + _kappa(combined, authors["b"])) / 2
    assert result["final_label_kappa"] == pytest.approx(final)
    assert result["final_label_meets_target"] is (final >= agreement.THRESHOLD)
    assert result["members"] == ["gemma", "granite"] and result["n"] == 30
    assert result["decision"] == agreement.fallback_decision(result["author_kappa"], result["human_judge_kappa"])
    exact = _run(authors["a"], authors["a"], {"a": authors["a"], "b": authors["a"]})
    assert exact["final_label_kappa"] == pytest.approx(1.0) and exact["final_label_meets_target"] is True
    noisy = _run(gemma, granite, {"a": _labels(_perturb(BASE, 2)), "b": _labels(_perturb(BASE, 2, 2))})
    assert noisy["final_label_meets_target"] is False


def test_four_decisions() -> None:
    good, mid = _labels(BASE), _labels(_perturb(BASE, 5))
    constant = _labels([1] * 30)
    scrambled = _labels(_perturb(BASE, 1))
    cases = {
        "judges_reliable": _run(good, good, {"a": good, "b": good}),
        "revise_once": _run(scrambled, scrambled, {"a": good, "b": mid}),
        "subjective": _run(good, good, {"a": good, "b": scrambled}),
        "undetermined": _run(constant, constant, {"a": constant, "b": good}),
    }
    assert {name: block["decision"] for name, block in cases.items()} == {
        name: name for name in cases
    }
