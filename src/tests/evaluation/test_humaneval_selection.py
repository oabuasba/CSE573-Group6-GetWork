from __future__ import annotations

import json
from pathlib import Path

import pytest
from humaneval_helpers import SEED, SYSTEMS, make_inputs

from getwork.evaluation.humaneval import layout, selection

pytestmark = pytest.mark.usefixtures("offline")


def _pools(tmp_path: Path) -> list[selection.QueryPool]:
    # 20 queries per direction: with fewer, a total of exactly 40 pairs is not reachable
    data = make_inputs(tmp_path, n_resumes=20, n_postings=20)
    return selection.read_query_pools(data.topk, layout.DEFAULT_SYSTEM_MAP)


def test_read_query_pools(tmp_path: Path) -> None:
    data = make_inputs(tmp_path)
    pools = selection.read_query_pools(data.topk, layout.DEFAULT_SYSTEM_MAP)
    keys = [(p.direction, p.query_id) for p in pools]
    assert len(pools) == 16 and keys == sorted(keys)
    for pool in pools:
        assert set(pool.top) == set(SYSTEMS)
        assert pool.pool == sorted({p for top in pool.top.values() for p in top})

    legacy = make_inputs(tmp_path / "legacy", legacy=True)
    topk = legacy.root / "eval/plus/experiments/confirm_test/topk.json"
    mapping = layout.parse_system_map("B2=B2 record,Full=Chosen")
    raw = json.loads(topk.read_text())
    got = selection.read_query_pools(topk, mapping)
    first = got[0]
    assert first.top["B2"] == raw[first.direction]["B2 record"][first.query_id]
    assert first.top["Full"] == raw[first.direction]["Chosen"][first.query_id]
    assert first.top["B2"] != raw[first.direction]["B2"][first.query_id]

    raw = json.loads(data.topk.read_text())
    for broken in ("missing", "short", "duplicate"):
        bad = json.loads(json.dumps(raw))
        query = next(iter(bad["resume_to_posting"]["Full"]))
        if broken == "missing":
            del bad["resume_to_posting"]["Full"]
        elif broken == "short":
            bad["resume_to_posting"]["Full"][query] = bad["resume_to_posting"]["Full"][query][:9]
        else:
            top = bad["resume_to_posting"]["Full"][query]
            top[1] = top[0]
        path = tmp_path / f"{broken}.json"
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            selection.read_query_pools(path, layout.DEFAULT_SYSTEM_MAP)


def test_pair_origins_and_resolve(tmp_path: Path) -> None:
    data = make_inputs(tmp_path)
    pools = selection.read_query_pools(data.topk, layout.DEFAULT_SYSTEM_MAP)
    origins = selection.pair_origins(pools)
    assert set(origins) == {p for q in pools for p in q.pool}
    for pair_id, origin in origins.items():
        owners = [(q.direction, q.query_id) for q in pools if pair_id in q.pool]
        assert origin == min(owners)
    assert len(origins) < sum(len(q.pool) for q in pools)

    resumes = sorted({r for _, r, _ in data.pairs})
    postings = sorted({j for _, _, j in data.pairs})
    got = selection.resolve_pairs(origins, SEED, resumes, postings)
    expected = [selection.PoolPair(*row) for row in data.pairs if row[0] in origins]
    assert got == expected


def test_resolve_pairs_unresolved(tmp_path: Path) -> None:
    data = make_inputs(tmp_path)
    pools = selection.read_query_pools(data.topk, layout.DEFAULT_SYSTEM_MAP)
    origins = selection.pair_origins(pools)
    resumes = sorted({r for _, r, _ in data.pairs})
    postings = sorted({j for _, _, j in data.pairs})
    with pytest.raises(ValueError, match=r"\d+ pooled pair ids.*first 5"):
        selection.resolve_pairs(origins, SEED + 1, resumes, postings)


def _distinct(chosen: list[selection.QueryPool]) -> int:
    return len({p for q in chosen for p in q.pool})


def test_choose_queries_exact(tmp_path: Path) -> None:
    pools = _pools(tmp_path)
    for target in (40, 60, 80):
        chosen = selection.choose_queries(pools, target, 0)
        assert _distinct(chosen) == target
        resume = sum(q.direction == "resume_to_posting" for q in chosen)
        assert chosen[0].direction == "resume_to_posting"
        assert abs(resume - (len(chosen) - resume)) <= 1


def test_choose_queries_deterministic_and_errors(tmp_path: Path) -> None:
    pools = _pools(tmp_path)
    key = lambda chosen: [(q.direction, q.query_id) for q in chosen]  # noqa: E731
    base = key(selection.choose_queries(pools, 60, 0))
    assert base == key(selection.choose_queries(pools, 60, 0))
    assert any(base != key(selection.choose_queries(pools, 60, s)) for s in range(1, 6))
    total = len({p for q in pools for p in q.pool})
    for target in (1, 0, total + 1):
        with pytest.raises(ValueError, match=str(target)):
            selection.choose_queries(pools, target, 0)


def test_order_pairs_query_complete(tmp_path: Path) -> None:
    pools = _pools(tmp_path)
    chosen = selection.choose_queries(pools, 60, 0)
    order, ends = selection.order_pairs(chosen, 0)
    assert len(order) == len(set(order)) == _distinct(chosen)
    assert ends == sorted(ends) and ends[-1] == len(order)
    position = {p: i for i, p in enumerate(order)}
    for query, end in zip(chosen, ends):
        assert all(position[p] < end for p in query.pool)
    first, second = chosen[0], chosen[1]
    assert set(order[: ends[0]]) == set(first.pool)
    assert set(order[ends[0] : ends[1]]) == set(second.pool) - set(first.pool)
    assert selection.order_pairs(chosen, 0) == (order, ends)
    assert selection.order_pairs(chosen, 1)[0] != order
