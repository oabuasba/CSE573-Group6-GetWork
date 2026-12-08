import csv
from pathlib import Path

import pytest

from getwork import paths
from getwork.difficulty import export, store
from getwork.difficulty.store import BatchOutcome, Rating

pytestmark = pytest.mark.usefixtures("offline")

LEVELS = ("easy", "medium", "hard")
BIG = [f"Skill {i:02d}" for i in range(20)]
SMALL = ["React", "CSS", "TypeScript"]
FAILED = ["Docker", "Kubernetes"]


def batch(batch_id: str, cluster_id: int, cluster: str, n: int, ok: bool = True) -> BatchOutcome:
    return BatchOutcome(
        batch_id=batch_id, cluster_id=cluster_id, cluster=cluster, n_skills=n,
        status="ok" if ok else "failed", calls=1 if ok else 3,
        reason="" if ok else "replies rejected", last_error="",
    )


def ratings_file() -> store.RatingsFile:
    """A 20-skill cluster, a 3-skill cluster, and a failed part of the 3-skill cluster."""
    ratings = [
        *(Rating(s, 0, "Big Cluster", LEVELS[i % 3], "c0") for i, s in enumerate(BIG)),
        *(Rating(s, 1, "Web Development", "medium", "c1-p1") for s in SMALL),
        *(Rating(s, 1, "Web Development", None, "c1-p2") for s in FAILED),
    ]
    batches = [
        batch("c0", 0, "Big Cluster", len(BIG)),
        batch("c1-p1", 1, "Web Development", len(SMALL)),
        batch("c1-p2", 1, "Web Development", len(FAILED), ok=False),
    ]
    return store.make_ratings_file(
        taxonomy_version="sha256:aaaaaaaaaaaa", alias_table_version="sha256:bbbbbbbbbbbb",
        prompt_version="difficulty_v1", prompt_sha256="0" * 64, model="fixture-model",
        backend="voyager", temperature=0.0, reasoning_effort="none",
        batches=batches, ratings=ratings,
    )


def write_tree(root: Path) -> store.RatingsFile:
    data = ratings_file()
    store.write_ratings(paths.difficulty_dir(root) / store.RATINGS_FILE, data)
    return data


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_export_writes_csvs(tmp_path: Path) -> None:
    data = write_tree(tmp_path)
    result = export.export_files(tmp_path, per_cluster=5, seed=0)

    out = tmp_path / "difficulty"
    assert result == {
        "ratings_csv": str(out / "skill_difficulty.csv"),
        "spotcheck_csv": str(out / "spotcheck.csv"),
        "n_ratings": 25,
        "n_sample": 8,
    }
    with open(out / "skill_difficulty.csv", encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == export.RATINGS_COLUMNS
    rows = read_csv(out / "skill_difficulty.csv")
    assert [r["skill"] for r in rows] == [r.skill for r in data.ratings]
    assert rows[0] == {"skill": "Skill 00", "cluster_id": "0", "cluster": "Big Cluster",
                       "difficulty": "easy", "batch_id": "c0"}
    assert rows[-1]["difficulty"] == ""

    with open(out / "spotcheck.csv", encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == export.SPOTCHECK_COLUMNS
    sample = read_csv(out / "spotcheck.csv")
    assert all(r["agree_author_1"] == r["agree_author_2"] == r["note"] == "" for r in sample)
    assert all(r["difficulty"] in LEVELS for r in sample)
    assert not {r["skill"] for r in sample} & set(FAILED)
    assert [r["cluster_id"] for r in sample].count("0") == 5
    assert sorted(r["skill"] for r in sample if r["cluster_id"] == "1") == sorted(SMALL)


def test_spotcheck_is_seeded_per_cluster() -> None:
    data = ratings_file()
    first = export.spotcheck_sample(data, per_cluster=5, seed=0)
    again = export.spotcheck_sample(data, per_cluster=5, seed=0)
    other = export.spotcheck_sample(data, per_cluster=5, seed=1)

    assert first == again
    big_first = [r.skill for r in first if r.cluster_id == 0]
    assert big_first != [r.skill for r in other if r.cluster_id == 0]
    assert all(r.difficulty is not None for r in first + other)
    big = [r.skill for r in first if r.cluster_id == 0]
    assert big == sorted(big, key=BIG.index)
    assert [r.cluster_id for r in first] == [0] * 5 + [1] * 3
    assert len(export.spotcheck_sample(data, per_cluster=2, seed=0)) == 4
    with pytest.raises(ValueError):
        export.spotcheck_sample(data, per_cluster=0, seed=0)


def test_spotcheck_not_overwritten(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="run skill-difficulty rate first"):
        export.export_files(tmp_path)

    write_tree(tmp_path)
    spot = tmp_path / "difficulty" / "spotcheck.csv"
    spot.write_text("my answers\n", encoding="utf-8")
    with pytest.raises(ValueError, match="already exists and may hold your answers"):
        export.export_files(tmp_path)
    assert spot.read_text(encoding="utf-8") == "my answers\n"
    assert not (tmp_path / "difficulty" / "skill_difficulty.csv").exists()

    result = export.export_files(tmp_path, force=True)
    assert result["n_sample"] == 8
    assert spot.read_text(encoding="utf-8").startswith("cluster_id,cluster,skill")
