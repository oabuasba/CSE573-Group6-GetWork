"""Query pools of the final systems, pair-id resolution and the choice of whole queries."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from getwork import fileio
from getwork.evaluation import pairs

TOP_SIZE = 10
MAX_ATTEMPTS = 20000
SHOWN_UNRESOLVED = 5


@dataclass(frozen=True)
class PoolPair:
    pair_id: str
    resume_id: str
    posting_id: str


@dataclass(frozen=True)
class QueryPool:
    direction: str
    query_id: str
    top: dict[str, list[str]]  # system id -> the 10 pair ids in rank order
    pool: list[str]  # sorted distinct union of the three top lists


def _check_top(top: object, where: str) -> list[str]:
    if (
        not isinstance(top, list)
        or len(top) != TOP_SIZE
        or not all(isinstance(p, str) for p in top)
        or len(set(top)) != TOP_SIZE
    ):
        raise ValueError(f"{where}: expected {TOP_SIZE} distinct pair ids")
    return top


def _system_queries(topk: Mapping, path: Path, direction: str, name: str) -> Mapping:
    queries = topk[direction].get(name) if isinstance(topk[direction], dict) else None
    if not isinstance(queries, dict):
        raise ValueError(f"{path}: {direction} has no system {name!r}")
    return queries


def read_query_pools(topk_path: Path, systems: Mapping[str, str]) -> list[QueryPool]:
    topk = fileio.read_json(topk_path)
    if not isinstance(topk, dict) or any(d not in topk for d in pairs.DIRECTIONS):
        raise ValueError(f"{topk_path}: expected a JSON object with {list(pairs.DIRECTIONS)}")
    result: list[QueryPool] = []
    for direction in sorted(pairs.DIRECTIONS):
        queries_by_system = {
            cc6: _system_queries(topk, topk_path, direction, name) for cc6, name in systems.items()
        }
        first = next(iter(queries_by_system.values()))
        for query_id in sorted(first):
            tops: dict[str, list[str]] = {}
            for cc6, queries in queries_by_system.items():
                where = f"{topk_path}: {direction} {systems[cc6]!r} query {query_id!r}"
                if query_id not in queries:
                    raise ValueError(f"{where} is missing")
                tops[cc6] = _check_top(queries[query_id], where)
            pool = sorted({p for top in tops.values() for p in top})
            result.append(QueryPool(direction=direction, query_id=query_id, top=tops, pool=pool))
        for cc6, queries in queries_by_system.items():
            extra = set(queries) - set(first)
            if extra:
                raise ValueError(f"{topk_path}: {direction} {systems[cc6]!r} has other queries")
    return result


def pair_origins(pools: Sequence[QueryPool]) -> dict[str, tuple[str, str]]:
    origins: dict[str, tuple[str, str]] = {}
    for pool in sorted(pools, key=lambda q: (q.direction, q.query_id)):
        for pair_id in pool.pool:
            origins.setdefault(pair_id, (pool.direction, pool.query_id))
    return origins


def _resolve_group(
    direction: str, query_id: str, wanted: set[str], seed: int,
    resume_ids: Sequence[str], posting_ids: Sequence[str],
) -> list[PoolPair]:  # fmt: skip
    candidates = posting_ids if direction == pairs.RESUME_TO_POSTING else resume_ids
    found: list[PoolPair] = []
    for doc_id in candidates:
        resume_id, posting_id = pairs.pair_key(direction, query_id, doc_id)
        pair_id = pairs.make_pair_id(seed, resume_id, posting_id)
        if pair_id in wanted:
            found.append(PoolPair(pair_id=pair_id, resume_id=resume_id, posting_id=posting_id))
    return found


def resolve_pairs(
    origins: Mapping[str, tuple[str, str]], seed: int,
    resume_ids: Sequence[str], posting_ids: Sequence[str],
) -> list[PoolPair]:  # fmt: skip
    groups: dict[tuple[str, str], set[str]] = {}
    for pair_id, origin in origins.items():
        groups.setdefault(origin, set()).add(pair_id)
    resolved: dict[str, PoolPair] = {}
    for (direction, query_id), wanted in sorted(groups.items()):
        for pair in _resolve_group(direction, query_id, wanted, seed, resume_ids, posting_ids):
            resolved[pair.pair_id] = pair
    missing = sorted(set(origins) - set(resolved))
    if missing:
        raise ValueError(
            f"{len(missing)} pooled pair ids did not resolve (first {SHOWN_UNRESOLVED}: "
            f"{missing[:SHOWN_UNRESOLVED]}); the seed or the id universe differs"
        )
    return [resolved[pair_id] for pair_id in sorted(resolved)]


def _attempt_order(pools: Sequence[QueryPool], seed: int, attempt: int) -> list[QueryPool]:
    rng = random.Random(f"{seed}:{attempt}")
    lists = []
    for direction in (pairs.RESUME_TO_POSTING, "posting_to_resume"):
        own = sorted((q for q in pools if q.direction == direction), key=lambda q: q.query_id)
        rng.shuffle(own)
        lists.append(own)
    order: list[QueryPool] = []
    turn = 0
    while lists[0] or lists[1]:
        source = lists[turn % 2] or lists[1 - turn % 2]
        order.append(source.pop(0))
        turn += 1
    return order


def _prefix_reaching(order: Sequence[QueryPool], target: int) -> list[QueryPool] | None:
    seen: set[str] = set()
    for index, query in enumerate(order):
        seen.update(query.pool)
        if len(seen) == target:
            return list(order[: index + 1])
        if len(seen) > target:
            return None
    return None


def choose_queries(
    pools: Sequence[QueryPool], target: int, seed: int, max_attempts: int = MAX_ATTEMPTS
) -> list[QueryPool]:
    total = len({p for q in pools for p in q.pool})
    smallest = min((len(q.pool) for q in pools), default=0)
    if target < max(1, smallest) or target > total:
        raise ValueError(f"no choice of whole queries has exactly {target} distinct pairs")
    for attempt in range(max_attempts):
        chosen = _prefix_reaching(_attempt_order(pools, seed, attempt), target)
        if chosen is not None:
            return chosen
    raise ValueError(f"no choice of whole queries has exactly {target} distinct pairs")


def order_pairs(chosen: Sequence[QueryPool], seed: int) -> tuple[list[str], list[int]]:
    seen: set[str] = set()
    order: list[str] = []
    ends: list[int] = []
    for query in chosen:
        new = sorted(p for p in query.pool if p not in seen)
        random.Random(f"{seed}:{query.direction}:{query.query_id}").shuffle(new)
        seen.update(new)
        order.extend(new)
        ends.append(len(order))
    return order, ends


