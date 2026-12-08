from pathlib import Path

import pytest

from getwork import paths
from getwork.difficulty import index, store
from getwork.difficulty.store import BatchOutcome, Rating

pytestmark = pytest.mark.usefixtures("offline")

TAXONOMY_VERSION = "sha256:aaaaaaaaaaaa"
OK_BATCH = BatchOutcome(
    batch_id="c0", cluster_id=0, cluster="Web Development", n_skills=3,
    status="ok", calls=1, reason="", last_error="",
)
FAILED_BATCH = BatchOutcome(
    batch_id="noise", cluster_id=None, cluster="Other", n_skills=1,
    status="failed", calls=3, reason="replies rejected", last_error="",
)
RATINGS = (
    Rating(skill="CSS", cluster_id=0, cluster="Web Development", difficulty="easy", batch_id="c0"),
    Rating(skill="React", cluster_id=0, cluster="Web Development", difficulty="medium", batch_id="c0"),
    Rating(skill="Kubernetes", cluster_id=0, cluster="Web Development", difficulty="hard", batch_id="c0"),
    Rating(skill="Bash", cluster_id=None, cluster="Other", difficulty=None, batch_id="noise"),
)


def make_file(taxonomy_version: str = TAXONOMY_VERSION) -> store.RatingsFile:
    return store.make_ratings_file(
        taxonomy_version=taxonomy_version, alias_table_version="sha256:bbbbbbbbbbbb",
        prompt_version="difficulty_v1", prompt_sha256="0" * 64, model="fixture-model",
        backend="voyager", temperature=0.0, reasoning_effort="none",
        batches=[OK_BATCH, FAILED_BATCH], ratings=list(RATINGS),
    )


def ratings_path(root: Path) -> Path:
    return paths.difficulty_dir(root) / store.RATINGS_FILE


def test_lookup_and_for_skills() -> None:
    idx = index.DifficultyIndex(make_file())
    assert idx.lookup("kubernetes ") == "hard"
    assert idx.lookup("CSS") == "easy"
    assert idx.lookup("Haskell") is None
    assert idx.lookup("Bash") is None
    assert idx.n_rated == 3
    assert idx.data == make_file()
    got = idx.for_skills(["react", "Kubernetes", "Bash", "Haskell"])
    assert got == {"react": "medium", "Kubernetes": "hard"}
    assert idx.for_skills([]) == {}


def test_load_index_reasons(tmp_path: Path) -> None:
    path = ratings_path(tmp_path)
    assert index.load_index(tmp_path, TAXONOMY_VERSION) == (None, f"no ratings file at {path}")

    path.parent.mkdir(parents=True)
    path.write_text("{", encoding="utf-8")
    loaded, reason = index.load_index(tmp_path, TAXONOMY_VERSION)
    assert loaded is None
    assert reason.startswith(f"ratings file {path} is malformed: ")

    store.write_ratings(path, make_file(taxonomy_version="sha256:cccccccccccc"))
    loaded, reason = index.load_index(tmp_path, TAXONOMY_VERSION)
    assert loaded is None
    assert reason == (
        f"ratings file {path} is for taxonomy sha256:cccccccccccc, this tree has {TAXONOMY_VERSION}"
    )

    store.write_ratings(path, make_file())
    loaded, reason = index.load_index(tmp_path, TAXONOMY_VERSION)
    assert reason == ""
    assert loaded is not None and loaded.data == make_file() and loaded.n_rated == 3
