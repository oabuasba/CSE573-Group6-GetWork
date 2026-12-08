"""Rating batches (one per cluster), the difficulty prompt, and validation of a batch reply."""

from __future__ import annotations

import functools
import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from getwork.alias import normalize
from getwork.difficulty.store import DIFFICULTY_LEVELS, Difficulty
from getwork.llm.validated import parse_json_object
from getwork.taxonomy.model import OTHER, Taxonomy

PROMPT_VERSION: str = "difficulty_v1"
MAX_BATCH_SKILLS: int = 200
NOISE_BATCH: str = "noise"
NOISE_GROUP_LINE: str = "GROUP: none (these skills fit no group)"
MAX_LISTED_NAMES: int = 10


@dataclass(frozen=True)
class Batch:
    batch_id: str  # "c{id}", "c{id}-p{part}", "noise" or "noise-p{part}" (part from 1)
    cluster_id: int | None  # None for noise
    cluster: str  # cluster name, or "Other" for noise
    skills: tuple[str, ...]  # taxonomy member order


def _cut(base_id: str, cluster_id: int | None, cluster: str, skills: Sequence[str],
         max_skills: int) -> list[Batch]:
    parts = [tuple(skills[i:i + max_skills]) for i in range(0, len(skills), max_skills)]
    if len(parts) == 1:
        return [Batch(batch_id=base_id, cluster_id=cluster_id, cluster=cluster, skills=parts[0])]
    return [
        Batch(batch_id=f"{base_id}-p{n}", cluster_id=cluster_id, cluster=cluster, skills=part)
        for n, part in enumerate(parts, start=1)
    ]


def make_batches(tax: Taxonomy, max_skills: int = MAX_BATCH_SKILLS) -> list[Batch]:
    """Clusters in id order, each cut into consecutive parts of at most max_skills (suffix -p{part}
    only when there is more than one part); then noise skills (if any) cut the same way.
    ValueError when max_skills < 1."""
    if max_skills < 1:
        raise ValueError(f"max_skills must be at least 1, got {max_skills}")
    batches: list[Batch] = []
    for cluster in sorted(tax.clusters, key=lambda c: c.id):
        batches += _cut(f"c{cluster.id}", cluster.id, cluster.name, cluster.skills, max_skills)
    batches += _cut(NOISE_BATCH, None, OTHER, tax.noise, max_skills)
    return batches


@functools.cache
def load_prompt(version: str = PROMPT_VERSION) -> str:
    path = Path(__file__).parent / "prompts" / f"{version}.md"
    return path.read_text(encoding="utf-8")


def prompt_sha256(version: str = PROMPT_VERSION) -> str:
    return hashlib.sha256(load_prompt(version).encode("utf-8")).hexdigest()


def build_user_message(batch: Batch) -> str:
    group = NOISE_GROUP_LINE if batch.cluster_id is None else f"GROUP: {batch.cluster}"
    lines = [group, f"SKILLS ({len(batch.skills)}):", *(f"- {skill}" for skill in batch.skills)]
    return "\n".join(lines)


def _names(names: Sequence[str]) -> str:
    text = ", ".join(names[:MAX_LISTED_NAMES])
    remaining = len(names) - MAX_LISTED_NAMES
    return text + (f" and {remaining} more" if remaining > 0 else "")


def _reply_items(text: str) -> list[tuple[str, str]]:
    """(skill, difficulty) pairs as written in the reply, after the shape checks."""
    ratings = parse_json_object(text).get("ratings")
    if not isinstance(ratings, list):
        raise ValueError('"ratings" must be a list')
    for item in ratings:
        is_valid = (isinstance(item, dict) and isinstance(item.get("skill"), str)
                    and isinstance(item.get("difficulty"), str))
        if not is_valid:
            raise ValueError('each rating must be an object with string "skill" and "difficulty"')
    return [(item["skill"], item["difficulty"]) for item in ratings]


def _check_set(items: Sequence[tuple[str, str]], batch: Batch) -> None:
    listed = {normalize.normalize_key(skill) for skill in batch.skills}
    seen: set[str] = set()
    repeated: dict[str, str] = {}
    extra: list[str] = []
    for skill, _ in items:
        key = normalize.normalize_key(skill)
        if key in seen:
            repeated.setdefault(key, skill)
        elif key not in listed:
            extra.append(skill)
        seen.add(key)
    if repeated:
        raise ValueError(f"rate each skill once; repeated: {_names(list(repeated.values()))}")
    missing = [skill for skill in batch.skills if normalize.normalize_key(skill) not in seen]
    parts = []
    if missing:
        parts.append(f"missing ratings for {len(missing)} skills: {_names(missing)}")
    if extra:
        parts.append(f"not in the list, rate only the listed skills: {_names(extra)}")
    if parts:
        raise ValueError("; ".join(parts))


def parse_ratings(text: str, batch: Batch) -> dict[str, Difficulty]:
    """{skill as written in batch.skills: level}. ValueError (fed back to the model) checks, in
    order: JSON object, list shape, item shape, levels, repeats, then missing and extra skills."""
    items = _reply_items(text)
    levels: dict[str, Difficulty] = {}
    for skill, value in items:
        level = value.strip().casefold()
        if level not in DIFFICULTY_LEVELS:
            raise ValueError(f"{skill!r} has difficulty {value!r}; use easy, medium or hard")
        levels.setdefault(normalize.normalize_key(skill), cast(Difficulty, level))
    _check_set(items, batch)
    return {skill: levels[normalize.normalize_key(skill)] for skill in batch.skills}
