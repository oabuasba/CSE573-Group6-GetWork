"""Rate skill batches with the model: one validated call per batch, failures kept per batch."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from getwork.difficulty import batches, store
from getwork.difficulty.batches import Batch
from getwork.difficulty.store import BatchOutcome, Difficulty, Rating
from getwork.llm.client import LLMClient, LLMRequest, PermanentLLMError
from getwork.llm.retry import CallStats, RetriesExhausted, RetryConfig, Throttle
from getwork.llm.validated import ValidationExhausted, complete_validated
from getwork.taxonomy import naming

TEMPERATURE: float = 0.0
DEFAULT_MAX_TOKENS: int = 8192
FAILURE_REASONS: dict[type[Exception], str] = {
    ValidationExhausted: "replies rejected",
    RetriesExhausted: "retries exhausted",
    PermanentLLMError: "request refused",
}
_BATCH_FAILURES = tuple(FAILURE_REASONS)


@dataclass(frozen=True)
class RateConfig:
    model: str
    backend: str = "voyager"
    max_tokens: int = DEFAULT_MAX_TOKENS
    reasoning_effort: str | None = "none"
    max_validation_attempts: int = 3
    extra_body: Mapping[str, object] | None = None
    retry: RetryConfig = RetryConfig()


@dataclass
class RateResult:
    ratings: list[Rating]  # one per batch skill, batch order then member order
    outcomes: list[BatchOutcome]  # one per batch, batch order
    stats: CallStats  # summed over batches


@dataclass(frozen=True)
class _Env:
    """What every batch call needs; the Throttle is shared by the whole run."""

    client: LLMClient
    cfg: RateConfig
    throttle: Throttle
    sleep: Callable[[float], None]


@dataclass(frozen=True)
class _Rated:
    levels: dict[str, Difficulty] | None  # None when the batch failed
    reason: str
    last_error: str
    rejections: tuple[str, ...]
    stats: CallStats


def build_request(cfg: RateConfig, batch: Batch) -> LLMRequest:
    return LLMRequest(
        system=batches.load_prompt(),
        user=batches.build_user_message(batch),
        model=cfg.model,
        temperature=TEMPERATURE,
        max_tokens=cfg.max_tokens,
        reasoning_effort=cfg.reasoning_effort,
        response_schema=None,
        extra_body=cfg.extra_body,
    )


def _failure_reason(exc: Exception) -> str:
    return next(reason for kind, reason in FAILURE_REASONS.items() if isinstance(exc, kind))


def _rate_one(env: _Env, batch: Batch) -> _Rated:
    stats = CallStats()
    rejections: list[str] = []

    def recording_parse(text: str) -> dict[str, Difficulty]:
        try:
            return batches.parse_ratings(text, batch)
        except ValueError as exc:
            rejections.append(naming.short_reason(exc))
            raise

    try:
        levels = complete_validated(
            env.client,
            build_request(env.cfg, batch),
            recording_parse,
            cfg=env.cfg.retry,
            throttle=env.throttle,
            sleep=env.sleep,
            stats=stats,
            max_attempts=env.cfg.max_validation_attempts,
        )
    except _BATCH_FAILURES as exc:
        last_error = exc.last_error if isinstance(exc, ValidationExhausted) else ""
        return _Rated(
            levels=None,
            reason=_failure_reason(exc),
            last_error=last_error or (rejections[-1] if rejections else ""),
            rejections=tuple(rejections),
            stats=stats,
        )
    last_error = rejections[-1] if rejections else ""
    return _Rated(levels, "", last_error, tuple(rejections), stats)


def _batch_ratings(batch: Batch, levels: Mapping[str, Difficulty] | None) -> list[Rating]:
    return [
        Rating(
            skill=skill,
            cluster_id=batch.cluster_id,
            cluster=batch.cluster,
            difficulty=None if levels is None else levels[skill],
            batch_id=batch.batch_id,
        )
        for skill in batch.skills
    ]


def _outcome(batch: Batch, rated: _Rated) -> BatchOutcome:
    return BatchOutcome(
        batch_id=batch.batch_id,
        cluster_id=batch.cluster_id,
        cluster=batch.cluster,
        n_skills=len(batch.skills),
        status="failed" if rated.levels is None else "ok",
        calls=rated.stats.calls,
        reason=rated.reason,
        last_error=rated.last_error,
    )


def _progress_line(done: int, total: int, batch: Batch, rated: _Rated,
                   ratings: Sequence[Rating]) -> str:
    calls = rated.stats.calls
    if rated.levels is None:
        return f"failed {done}/{total}: batch {batch.batch_id} ({rated.reason}, calls {calls})"
    counts = store.level_counts(ratings)
    return (
        f"rated {done}/{total}: batch {batch.batch_id} {json.dumps(batch.cluster)} "
        f"{len(batch.skills)} skills (easy {counts['easy']}, medium {counts['medium']}, "
        f"hard {counts['hard']}; calls {calls})"
    )


def rate_batches(client: LLMClient, cfg: RateConfig, batches: Sequence[Batch], *,
                 sleep: Callable[[float], None] = time.sleep,
                 log: Callable[[str], None] | None = None) -> RateResult:
    """Sequential, one complete_validated per batch; a batch that fails for a FAILURE_REASONS
    error is recorded with unrated skills and the run continues. FatalLLMError propagates."""
    env = _Env(client=client, cfg=cfg, throttle=Throttle(), sleep=sleep)
    result = RateResult(ratings=[], outcomes=[], stats=CallStats())
    emit = log if log is not None else (lambda line: None)
    for done, batch in enumerate(batches, start=1):
        rated = _rate_one(env, batch)
        ratings = _batch_ratings(batch, rated.levels)
        for attempt, reason in enumerate(rated.rejections, start=1):
            emit(f"rejected batch {batch.batch_id} attempt {attempt}: {reason}")
        emit(_progress_line(done, len(batches), batch, rated, ratings))
        result.ratings.extend(ratings)
        result.outcomes.append(_outcome(batch, rated))
        result.stats = naming.add_stats(result.stats, rated.stats)
    return result
