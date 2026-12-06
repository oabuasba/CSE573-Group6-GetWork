"""The D-13 numbers for one judge rule: judges against authors, and the decision."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from statistics import mean

from getwork.evaluation import agreement
from getwork.evaluation.humaneval import kstats


def _kappa_on(
    first: Mapping[str, int], second: Mapping[str, int], common: Sequence[str]
) -> float | None:
    shared = set(common)
    block = kstats.compare(
        {p: v for p, v in first.items() if p in shared},
        {p: v for p, v in second.items() if p in shared},
        clusters={}, draws=0,
    )  # fmt: skip
    return block["kappa"]


def _mean_or_none(values: Sequence[float | None]) -> float | None:
    if any(v is None for v in values):
        return None
    return mean(values)  # type: ignore[arg-type]


def rule_fallback(
    *,
    members: tuple[str, str],
    judges: Mapping[str, Mapping[str, int]],
    combined: Mapping[str, int],
    authors: Mapping[str, Mapping[str, int]],
    common: Sequence[str],
    author_block: Mapping[str, object],
    clusters: Mapping[str, int],
) -> dict:
    """D-13 for one rule: mean kappa of the two member judges against each author."""
    del clusters  # kappa point estimates only; kept so every rule block shares one call shape
    member_kappas = [
        _kappa_on(judges[member], author_labels, common)
        for member in members
        for author_labels in authors.values()
    ]
    human_judge_kappa = _mean_or_none(member_kappas)
    author_kappa = author_block["kappa"]
    final_kappa = _mean_or_none(
        [_kappa_on(combined, labels, common) for labels in authors.values()]
    )
    return {
        "members": list(members),
        "n": len(common),
        "author_kappa": author_kappa,
        "human_judge_kappa": human_judge_kappa,
        "decision": agreement.fallback_decision(author_kappa, human_judge_kappa),
        "final_label_kappa": final_kappa,
        "final_label_meets_target": (
            None if final_kappa is None else final_kappa >= agreement.THRESHOLD
        ),
    }
