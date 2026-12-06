"""Every statistic of the human evaluation as one JSON-ready dict."""

from __future__ import annotations

import bisect
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from getwork.evaluation.humaneval import fallback, humanmetrics, judgesrc, kstats, layout
from getwork.retrieval.inputs import DIRECTIONS


@dataclass(frozen=True)
class AnalysisInput:
    order: Sequence[str]
    authors: Mapping[str, Mapping[str, int]]
    judges: Mapping[str, Mapping[str, int]]
    key: Mapping[str, object]
    pace: Mapping[str, Mapping[str, object]]


@dataclass(frozen=True)
class _Scope:
    """The queries and pairs one half of the key covers."""

    queries: list[Mapping[str, object]]
    pair_ids: list[str]


def _plain(value: object) -> object:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def _validate(inp: AnalysisInput, half: str) -> list[str]:
    if half not in layout.HALVES:
        raise ValueError(f"unknown half {half!r}; choose from {list(layout.HALVES)}")
    authors = sorted(inp.authors)
    if len(authors) != 2:
        raise ValueError(f"exactly two authors are needed, found {authors}")
    missing = [j for j in judgesrc.REQUIRED_JUDGES if j not in inp.judges]
    if missing:
        raise ValueError(f"judge labels of {missing} are required for the final rule")
    return authors


def _positions(inp: AnalysisInput) -> dict[str, int]:
    positions = {p["pair_id"]: p["position"] for p in inp.key["pairs"]}  # type: ignore[attr-defined]
    unknown = sorted(
        {p for labels in inp.authors.values() for p in labels} | set(inp.order)
    )
    unknown = [p for p in unknown if p not in positions]
    if unknown:
        raise ValueError(f"{len(unknown)} pair ids are not in the answer key, first {unknown[0]}")
    return positions


def _scope(inp: AnalysisInput, positions: Mapping[str, int], half: str) -> _Scope:
    queries = list(inp.key["queries"])  # type: ignore[call-overload]
    if half == "all":
        return _Scope(queries=queries, pair_ids=list(inp.order))
    n_first = math.ceil(len(queries) / 2)
    boundary = queries[n_first - 1]["end"] if n_first else 0
    if half == "first":
        return _Scope(
            queries[:n_first], [p for p in inp.order if positions[p] < boundary]
        )  # fmt: skip
    return _Scope(queries[n_first:], [p for p in inp.order if positions[p] >= boundary])


def _check_coverage(inp: AnalysisInput, pair_ids: Sequence[str]) -> None:
    for name, labels in inp.judges.items():
        lacking = sum(p not in labels for p in pair_ids)
        if lacking:
            raise ValueError(
                f"judge {name} has no ok label for {lacking} of {len(pair_ids)} human pairs"
            )


def _check_final_labels(inp: AnalysisInput, pair_ids: Sequence[str]) -> None:
    final = judgesrc.combine(judgesrc.FINAL_RULE, inp.judges, pair_ids)
    expected = {p["pair_id"]: p["final_label"] for p in inp.key["pairs"]}  # type: ignore[attr-defined]
    for pair_id in pair_ids:
        if final[pair_id] != expected[pair_id]:
            raise ValueError(
                f"final label of {pair_id} differs from the key; "
                "the judge files changed since select"
            )


def _clusters(inp: AnalysisInput, positions: Mapping[str, int]) -> dict[str, int]:
    ends = [q["end"] for q in inp.key["queries"]]  # type: ignore[attr-defined]
    return {p: bisect.bisect_right(ends, pos) for p, pos in positions.items()}


def _restrict(labels: Mapping[str, int], keep: set[str]) -> dict[str, int]:
    return {p: v for p, v in labels.items() if p in keep}


def _mean_kappa(blocks: Mapping[str, Mapping[str, object]]) -> float | None:
    kappas = [b["kappa"] for b in blocks.values()]
    return None if any(k is None for k in kappas) else float(np.mean(kappas))  # type: ignore[arg-type]


def _vs_authors(
    labels: Mapping[str, int], authors: Mapping[str, Mapping[str, int]],
    clusters: Mapping[str, int], *, draws: int, seed: int,
) -> dict:  # fmt: skip
    vs = {
        a: kstats.compare(labels, author, clusters=clusters, draws=draws, seed=seed)
        for a, author in authors.items()
    }
    return {"vs": vs, "mean_kappa": _mean_kappa(vs)}


def _rule_names(judges: Mapping[str, object]) -> list[str]:
    return [r for r, members in judgesrc.PAIR_RULES.items() if all(m in judges for m in members)]


def _count_complete(queries: Sequence[Mapping[str, object]], indices: Sequence[int]) -> dict:
    return {d: sum(queries[i]["direction"] == d for i in indices) for d in DIRECTIONS}


def _ranking_metrics(
    scope: _Scope, inp: AnalysisInput, rules: Mapping[str, Mapping[str, int]],
    authors: list[str], *, resamples: int, seed: int,
) -> tuple[dict, dict | None]:  # fmt: skip
    label_sets = {**rules, **{a: inp.authors[a] for a in authors}}
    complete = humanmetrics.complete_queries(scope.queries, *label_sets.values())
    counts = _count_complete(scope.queries, complete)
    if any(counts[d] < layout.MIN_QUERIES_PER_DIRECTION for d in DIRECTIONS):
        return counts, None
    groups = humanmetrics.metrics_groups(
        scope.queries, complete, label_sets, n_boot=resamples, n_perm=resamples, seed=seed
    )
    tau = {rule: humanmetrics.tau_for(groups, rule, authors) for rule in rules}
    return counts, {"groups": groups["groups"], "tau": tau}


def analyze(
    inp: AnalysisInput, *, half: str = "all", draws: int = layout.DEFAULT_DRAWS,
    seed: int = 0, resamples: int = layout.METRIC_RESAMPLES,
) -> dict:  # fmt: skip
    authors = _validate(inp, half)
    positions = _positions(inp)
    scope = _scope(inp, positions, half)
    _check_coverage(inp, scope.pair_ids)
    _check_final_labels(inp, scope.pair_ids)
    common = [p for p in scope.pair_ids if all(p in inp.authors[a] for a in authors)]
    keep = set(common)
    clusters = _clusters(inp, positions)
    author_maps = {a: _restrict(inp.authors[a], keep) for a in authors}
    judge_maps = {j: _restrict(m, keep) for j, m in inp.judges.items()}
    block = kstats.compare(
        author_maps[authors[0]], author_maps[authors[1]],
        clusters=clusters, draws=draws, seed=seed,
    )  # fmt: skip
    rule_names = _rule_names(inp.judges)
    every_pair = list(positions)
    rule_labels = {r: judgesrc.combine(r, inp.judges, every_pair) for r in rule_names}
    combined = {r: _restrict(rule_labels[r], keep) for r in rule_names}
    counts, metrics = _ranking_metrics(
        scope, inp, rule_labels, authors, resamples=resamples, seed=seed
    )
    result = {
        "schema": layout.SCHEMA, "half": half, "n_exported": len(scope.pair_ids),
        "authors": authors,
        "n_labeled": {a: sum(p in inp.authors[a] for p in scope.pair_ids) for a in authors},
        "n_common": len(common), "powered": len(common) >= layout.MIN_POWERED,
        "n_queries": len(scope.queries), "n_complete_queries": counts,
        "final_rule": judgesrc.FINAL_RULE, "systems": inp.key["systems"],
        "author_vs_author": block,
        "judges": {
            j: _vs_authors(m, author_maps, clusters, draws=draws, seed=seed)
            for j, m in judge_maps.items()
        },
        "rules": {
            r: _vs_authors(combined[r], author_maps, clusters, draws=draws, seed=seed)
            for r in rule_names
        },
        "fallback": {
            r: fallback.rule_fallback(
                members=judgesrc.PAIR_RULES[r], judges=judge_maps, combined=combined[r],
                authors=author_maps, common=common, author_block=block, clusters=clusters,
            )
            for r in rule_names
        },
        "metrics": metrics,
        "pace": inp.pace,
    }  # fmt: skip
    result["decision"] = result["fallback"][judgesrc.FINAL_RULE]["decision"]
    return _plain(result)  # type: ignore[return-value]


def pilot_summary(
    order: Sequence[str], authors: Mapping[str, Mapping[str, int]],
    pace: Mapping[str, Mapping[str, object]], n_pairs: int, queries: int,
) -> dict:  # fmt: skip
    names = sorted(authors)
    if len(names) != 2:
        raise ValueError(f"exactly two authors are needed, found {names}")
    pilot = list(order[:n_pairs])
    for name in names:
        lacking = sum(p not in authors[name] for p in pilot)
        if lacking:
            raise ValueError(f"{name} has not labeled {lacking} of the {len(pilot)} pilot pairs")
    maps = [{p: authors[a][p] for p in pilot} for a in names]
    block = kstats.compare(maps[0], maps[1], clusters={p: 0 for p in pilot}, draws=0)
    return _plain(
        {"n_pairs": n_pairs, "queries": queries, "authors": names,
         "author_vs_author": block, "pace": pace}
    )  # type: ignore[return-value]  # fmt: skip
