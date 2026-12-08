"""Skill difficulty ratings file (CC-22): shape, content version, write and validated read."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from getwork import fileio
from getwork.alias import normalize

Difficulty = Literal["easy", "medium", "hard"]
BatchStatus = Literal["ok", "failed"]
DIFFICULTY_LEVELS: tuple[str, ...] = ("easy", "medium", "hard")
BATCH_STATUSES: tuple[str, ...] = ("ok", "failed")
FILE_FORMAT: str = "skill_difficulty_v1"
RATINGS_FILE: str = "skill_difficulty.json"
SCOPE_NOTE: str = (
    "Each skill was rated next to the other skills of its cluster, "
    "so levels are most comparable within a cluster."
)
VERSION_PREFIX = "sha256:"
VERSION_HEX_CHARS = 12
UNRATED = "unrated"


@dataclass(frozen=True)
class Rating:
    skill: str  # taxonomy spelling
    cluster_id: int | None  # None for a noise skill
    cluster: str  # cluster name, or "Other" for a noise skill
    difficulty: Difficulty | None  # None when the skill's batch failed
    batch_id: str


@dataclass(frozen=True)
class BatchOutcome:
    batch_id: str
    cluster_id: int | None
    cluster: str
    n_skills: int
    status: BatchStatus
    calls: int  # model calls made for this batch, retries included
    reason: str  # "" when ok; else "replies rejected" | "retries exhausted" | "request refused"
    last_error: str  # "" unless a reply was rejected; the last rejection reason, at most 300 characters


@dataclass(frozen=True)
class RatingsFile:
    version: str
    taxonomy_version: str
    alias_table_version: str
    prompt_version: str
    prompt_sha256: str
    model: str
    backend: str
    temperature: float
    reasoning_effort: str | None
    batches: tuple[BatchOutcome, ...]
    ratings: tuple[Rating, ...]


def ratings_version(*, prompt_version: str, taxonomy_version: str, ratings: Sequence[Rating]) -> str:
    payload = {
        "prompt_version": prompt_version,
        "taxonomy_version": taxonomy_version,
        "ratings": [[r.skill, r.difficulty] for r in sorted(ratings, key=lambda r: r.skill)],
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    return VERSION_PREFIX + digest.hexdigest()[:VERSION_HEX_CHARS]


def _check_ratings(ratings: Sequence[Rating]) -> None:
    seen: set[str] = set()
    for r in ratings:
        if r.difficulty is not None and r.difficulty not in DIFFICULTY_LEVELS:
            raise ValueError(f"{r.skill!r} has difficulty {r.difficulty!r}; expected one of "
                             f"{DIFFICULTY_LEVELS} or null")
        key = normalize.normalize_key(r.skill)
        if key in seen:
            raise ValueError(f"skill {r.skill!r} is rated more than once")
        seen.add(key)


def _check_batches(batches: Sequence[BatchOutcome], ratings: Sequence[Rating]) -> None:
    by_id = {b.batch_id: b for b in batches}
    if len(by_id) != len(batches):
        raise ValueError("batch ids must be unique")
    for b in batches:
        if b.status not in BATCH_STATUSES:
            raise ValueError(f"batch {b.batch_id} has status {b.status!r}; expected ok or failed")
    counts = {batch_id: 0 for batch_id in by_id}
    for r in ratings:
        batch = by_id.get(r.batch_id)
        if batch is None:
            raise ValueError(f"skill {r.skill!r} names unknown batch {r.batch_id!r}")
        counts[r.batch_id] += 1
        if batch.status == "failed" and r.difficulty is not None:
            raise ValueError(f"skill {r.skill!r} is rated but its batch {r.batch_id} failed")
        if batch.status == "ok" and r.difficulty is None:
            raise ValueError(f"skill {r.skill!r} is unrated but its batch {r.batch_id} is ok")
    for b in batches:
        if counts[b.batch_id] != b.n_skills:
            raise ValueError(f"batch {b.batch_id} has n_skills {b.n_skills} "
                             f"but {counts[b.batch_id]} ratings")


def make_ratings_file(*, taxonomy_version: str, alias_table_version: str, prompt_version: str,
                      prompt_sha256: str, model: str, backend: str, temperature: float,
                      reasoning_effort: str | None, batches: Sequence[BatchOutcome],
                      ratings: Sequence[Rating]) -> RatingsFile:
    """Validate, then return the file with version = ratings_version(...); ValueError on any
    inconsistency between levels, skill keys, batch ids, batch sizes and batch status."""
    _check_ratings(ratings)
    _check_batches(batches, ratings)
    version = ratings_version(
        prompt_version=prompt_version, taxonomy_version=taxonomy_version, ratings=ratings
    )
    return RatingsFile(
        version=version,
        taxonomy_version=taxonomy_version,
        alias_table_version=alias_table_version,
        prompt_version=prompt_version,
        prompt_sha256=prompt_sha256,
        model=model,
        backend=backend,
        temperature=temperature,
        reasoning_effort=reasoning_effort,
        batches=tuple(batches),
        ratings=tuple(ratings),
    )


def level_counts(ratings: Sequence[Rating]) -> dict[str, int]:
    counts = {level: 0 for level in (*DIFFICULTY_LEVELS, UNRATED)}
    for r in ratings:
        counts[r.difficulty if r.difficulty is not None else UNRATED] += 1
    return counts


def write_ratings(path: Path, data: RatingsFile) -> None:
    obj = dataclasses.asdict(data)
    obj["batches"] = list(obj["batches"])
    obj["ratings"] = list(obj["ratings"])
    obj.update(
        format=FILE_FORMAT,
        scope_note=SCOPE_NOTE,
        n_skills=len(data.ratings),
        counts=level_counts(data.ratings),
    )
    fileio.write_json_atomic(path, obj)


# JSON type rules for the stored keys; derived keys (format aside) are not trusted on read.
_STR = (str,)
_INT = (int,)
_OPT_INT = (int, type(None))
_OPT_STR = (str, type(None))
_NUMBER = (int, float)
TOP_TYPES: dict[str, tuple[type, ...]] = {
    "version": _STR, "taxonomy_version": _STR, "alias_table_version": _STR,
    "prompt_version": _STR, "prompt_sha256": _STR, "model": _STR, "backend": _STR,
    "temperature": _NUMBER, "reasoning_effort": _OPT_STR, "batches": (list,), "ratings": (list,),
}
BATCH_TYPES: dict[str, tuple[type, ...]] = {
    "batch_id": _STR, "cluster_id": _OPT_INT, "cluster": _STR, "n_skills": _INT,
    "status": _STR, "calls": _INT, "reason": _STR, "last_error": _STR,
}
RATING_TYPES: dict[str, tuple[type, ...]] = {
    "skill": _STR, "cluster_id": _OPT_INT, "cluster": _STR, "difficulty": _OPT_STR,
    "batch_id": _STR,
}


def _check_types(obj: object, types: Mapping[str, tuple[type, ...]], where: str) -> dict:
    if not isinstance(obj, dict):
        raise ValueError(f"{where} must be an object")
    for key, allowed in types.items():
        if key not in obj:
            raise ValueError(f"{where} is missing key {key!r}")
        value = obj[key]
        if isinstance(value, bool) or not isinstance(value, allowed):
            raise ValueError(f"{where} key {key!r} has the wrong type")
    return obj


def _rebuild(raw: object) -> RatingsFile:
    if not isinstance(raw, dict):
        raise ValueError("the top level must be an object")
    if raw.get("format") != FILE_FORMAT:
        raise ValueError(f"format must be {FILE_FORMAT!r}, got {raw.get('format')!r}")
    top = _check_types(raw, TOP_TYPES, "file")
    batches = [BatchOutcome(**{k: b[k] for k in BATCH_TYPES})
               for b in (_check_types(b, BATCH_TYPES, "batch") for b in top["batches"])]
    ratings = [Rating(**{k: r[k] for k in RATING_TYPES})
               for r in (_check_types(r, RATING_TYPES, "rating") for r in top["ratings"])]
    return make_ratings_file(
        taxonomy_version=top["taxonomy_version"],
        alias_table_version=top["alias_table_version"],
        prompt_version=top["prompt_version"],
        prompt_sha256=top["prompt_sha256"],
        model=top["model"],
        backend=top["backend"],
        temperature=float(top["temperature"]),
        reasoning_effort=top["reasoning_effort"],
        batches=batches,
        ratings=ratings,
    )


def read_ratings(path: Path) -> RatingsFile:
    """FileNotFoundError passes through. ValueError "ratings file {path} is malformed: ..." for a
    bad shape or inconsistent content; "ratings file {path} version {stored} does not match
    {recomputed}" when the stored version is stale."""
    try:
        raw = fileio.read_json(path)
        data = _rebuild(raw)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"ratings file {path} is malformed: {exc}") from exc
    stored = raw["version"]
    if stored != data.version:
        raise ValueError(f"ratings file {path} version {stored} does not match {data.version}")
    return data
