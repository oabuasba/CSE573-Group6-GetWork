from __future__ import annotations

import json

import pytest

from getwork.evaluation.humaneval import analysis, judgesrc, kstats, layout

pytestmark = pytest.mark.usefixtures("offline")

R2P, P2R = "resume_to_posting", "posting_to_resume"
PER_QUERY = 10
N_QUERIES = 6
PAIRS = [f"p{i:02d}" for i in range(PER_QUERY * N_QUERIES)]
DRAWS, RESAMPLES = 40, 40


def _build_queries() -> list[dict]:
    queries = []
    for i in range(N_QUERIES):
        new = PAIRS[PER_QUERY * i : PER_QUERY * (i + 1)]
        pool = new + (PAIRS[PER_QUERY * i - 2 : PER_QUERY * i] if i else [])
        top = {"B1+": pool[:10], "B2": pool[-10:], "Full": pool[1:11][::-1]}
        direction = R2P if i % 2 == 0 else P2R
        queries.append({"direction": direction, "query_id": f"q{i}", "end": PER_QUERY * (i + 1),
                        "pool": sorted(pool), "top": top})  # fmt: skip
    return queries


def _shift(values: list[int], every: int, by: int = 1) -> list[int]:
    return [(v + by) % 3 if i % every == 0 else v for i, v in enumerate(values)]


def _maps() -> dict[str, dict[str, int]]:
    base = [(i + i // 4) % 3 for i in range(len(PAIRS))]
    return {
        "gemma": dict(zip(PAIRS, base)),
        "granite": dict(zip(PAIRS, _shift(base, 4, 2))),
        "llama": dict(zip(PAIRS, _shift(base, 3))),
        "kimi": dict(zip(PAIRS, _shift(base, 5))),
        "mimo": dict(zip(PAIRS, _shift(base, 6, 2))),
    }


def _make_input(**overrides: object) -> analysis.AnalysisInput:
    judges = _maps()
    final = judgesrc.combine("gemma+granite", judges, PAIRS)
    values = [final[p] for p in PAIRS]
    authors = {"ana": dict(zip(PAIRS, _shift(values, 7))), "bo": dict(zip(PAIRS, _shift(values, 5, 2)))}
    key = {
        "schema": 1, "systems": {"B1+": "B1+", "B2": "B2", "Full": "Full"},
        "queries": _build_queries(),
        "pairs": [{"pair_id": p, "position": i, "final_label": final[p]} for i, p in enumerate(PAIRS)],
    }  # fmt: skip
    pace = {a: {"n_timed": 3, "median_seconds": 40.0} for a in authors}
    fields = {"order": PAIRS, "authors": authors, "judges": judges, "key": key, "pace": pace}
    return analysis.AnalysisInput(**{**fields, **overrides})  # type: ignore[arg-type]


def _analyze(inp: analysis.AnalysisInput, **kwargs: object) -> dict:
    return analysis.analyze(inp, draws=DRAWS, resamples=RESAMPLES, **kwargs)  # type: ignore[arg-type]


def _clusters() -> dict[str, int]:
    return {p: i // PER_QUERY for i, p in enumerate(PAIRS)}


def test_analyze_blocks() -> None:
    inp = _make_input()
    result = _analyze(inp)
    assert result["authors"] == ["ana", "bo"] and result["n_exported"] == 60
    assert result["n_common"] == 60 and result["n_queries"] == 6
    assert result["final_rule"] == "gemma+granite" and result["systems"] == inp.key["systems"]
    clusters = _clusters()
    expect = kstats.compare(inp.authors["ana"], inp.authors["bo"], clusters=clusters, draws=DRAWS)
    assert result["author_vs_author"] == expect
    for name, judge in inp.judges.items():
        vs = result["judges"][name]["vs"]
        for author, labels in inp.authors.items():
            assert vs[author] == kstats.compare(judge, labels, clusters=clusters, draws=DRAWS)
        kappas = [vs[a]["kappa"] for a in inp.authors]
        assert result["judges"][name]["mean_kappa"] == pytest.approx(sum(kappas) / 2)
    final = {p: min(inp.judges["gemma"][p], inp.judges["granite"][p]) for p in PAIRS}
    rule = result["rules"]["gemma+granite"]["vs"]["ana"]
    assert rule == kstats.compare(final, inp.authors["ana"], clusters=clusters, draws=DRAWS)
    assert set(result["fallback"]) == set(judgesrc.PAIR_RULES) == set(result["rules"])
    assert result["decision"] == result["fallback"]["gemma+granite"]["decision"]
    json.dumps(result)


def test_analyze_metrics() -> None:
    result = _analyze(_make_input())
    assert result["n_complete_queries"] == {R2P: 3, P2R: 3}
    groups = result["metrics"]["groups"]
    expected = {f"{n}@human" for n in (*judgesrc.PAIR_RULES, "ana", "bo")}
    assert set(groups) == expected
    assert set(result["metrics"]["tau"]) == set(judgesrc.PAIR_RULES)
    assert groups["ana@human"]["directions"][R2P]["n_queries"] == 3
    assert result["metrics"]["tau"]["gemma+granite"]["nDCG@10"][R2P]["ana-vs-bo"] is not None


def _truncated(upto: int) -> analysis.AnalysisInput:
    base = _make_input()
    authors = {a: {p: v for p, v in m.items() if int(p[1:]) < upto} for a, m in base.authors.items()}
    return _make_input(authors=authors)


def test_partial_run_complete_queries() -> None:
    result = _analyze(_truncated(45))
    assert result["n_common"] == 45
    assert result["n_complete_queries"] == {R2P: 2, P2R: 2}
    for group in result["metrics"]["groups"].values():
        assert {d: v["n_queries"] for d, v in group["directions"].items()} == {R2P: 2, P2R: 2}
    thin = _analyze(_truncated(35))
    assert thin["n_complete_queries"] == {R2P: 2, P2R: 1} and thin["metrics"] is None


def test_pace_and_powered(monkeypatch: pytest.MonkeyPatch) -> None:
    inp = _make_input()
    result = _analyze(inp)
    assert result["pace"] == inp.pace and result["powered"] is False
    monkeypatch.setattr(layout, "MIN_POWERED", 60)
    assert _analyze(inp)["powered"] is True


def test_half_split() -> None:
    inp = _make_input()
    first, second = _analyze(inp, half="first"), _analyze(inp, half="second")
    assert first["n_exported"] == 30 and second["n_exported"] == 30
    assert first["n_queries"] == 3 and second["n_queries"] == 3
    assert first["n_exported"] + second["n_exported"] == _analyze(inp)["n_exported"]
    assert second["n_common"] == 30 and first["half"] == "first"


def _expect_error(match: str, **overrides: object) -> None:
    with pytest.raises(ValueError, match=match):
        _analyze(_make_input(**overrides))


def test_validation_errors() -> None:
    base = _make_input()
    ana = base.authors["ana"]
    _expect_error("two authors", authors={"ana": ana})
    _expect_error("two authors", authors={**base.authors, "cy": ana})
    _expect_error("granite", judges={k: v for k, v in base.judges.items() if k != "granite"})
    with pytest.raises(ValueError, match="half"):
        _analyze(base, half="middle")
    _expect_error("zz99", authors={**base.authors, "ana": {**ana, "zz99": 1}})
    pairs = [dict(p) for p in base.key["pairs"]]
    pairs[5]["final_label"] = (pairs[5]["final_label"] + 1) % 3
    with pytest.raises(ValueError, match=r"p05.*judge files changed"):
        _analyze(_make_input(key={**base.key, "pairs": pairs}))


def test_judge_coverage_names_model() -> None:
    judges = _maps()
    judges["kimi"] = {p: v for p, v in judges["kimi"].items() if p not in PAIRS[:7]}
    with pytest.raises(ValueError, match=r"kimi.*7"):
        _analyze(_make_input(judges=judges))


def test_pilot_summary() -> None:
    inp = _make_input()
    result = analysis.pilot_summary(PAIRS, inp.authors, inp.pace, 20, 2)
    assert result["n_pairs"] == 20 and result["queries"] == 2 and result["pace"] == inp.pace
    first = {p: inp.authors["ana"][p] for p in PAIRS[:20]}
    second = {p: inp.authors["bo"][p] for p in PAIRS[:20]}
    assert result["author_vs_author"] == kstats.compare(first, second, clusters={}, draws=0)
    assert set(result) == {"n_pairs", "queries", "authors", "author_vs_author", "pace"}
    short = {**inp.authors, "bo": {p: v for p, v in inp.authors["bo"].items() if p != "p07"}}
    with pytest.raises(ValueError, match="bo"):
        analysis.pilot_summary(PAIRS, short, inp.pace, 20, 2)
