"""Lookup over a skill difficulty ratings file, loaded once by the web app (CC-22, ADR-43).

No imports from getwork.llm, getwork.webapp or openai: the web app imports this module.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from getwork import paths
from getwork.alias import normalize
from getwork.difficulty import store
from getwork.difficulty.store import Difficulty, RatingsFile


class DifficultyIndex:
    def __init__(self, data: RatingsFile) -> None:
        self._data = data
        self._by_key: dict[str, Difficulty] = {
            normalize.normalize_key(r.skill): r.difficulty
            for r in data.ratings
            if r.difficulty is not None
        }

    @property
    def data(self) -> RatingsFile:
        return self._data

    @property
    def n_rated(self) -> int:
        return len(self._by_key)

    def lookup(self, skill: str) -> Difficulty | None:
        """By normalize_key; None for an unknown skill or one whose batch failed."""
        return self._by_key.get(normalize.normalize_key(skill))

    def for_skills(self, skills: Iterable[str]) -> dict[str, Difficulty]:
        """{skill exactly as given: level} for the rated ones only; unrated skills are left out."""
        levels = {skill: self.lookup(skill) for skill in skills}
        return {skill: level for skill, level in levels.items() if level is not None}


def load_index(root: Path, taxonomy_version: str) -> tuple[DifficultyIndex | None, str]:
    """(index, "") when the tree's ratings file reads and matches taxonomy_version, else
    (None, reason). Never raises for a missing, malformed or stale file."""
    path = paths.difficulty_dir(root) / store.RATINGS_FILE
    try:
        data = store.read_ratings(path)
    except FileNotFoundError:
        return None, f"no ratings file at {path}"
    except (ValueError, OSError) as exc:
        return None, f"{exc}"
    if data.taxonomy_version != taxonomy_version:
        return None, (
            f"ratings file {path} is for taxonomy {data.taxonomy_version}, "
            f"this tree has {taxonomy_version}"
        )
    return DifficultyIndex(data), ""
