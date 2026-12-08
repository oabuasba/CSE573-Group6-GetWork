import dataclasses
import json
from pathlib import Path

import pytest

from getwork import paths
from getwork.difficulty import store
from getwork.difficulty.store import BatchOutcome, Rating

pytestmark = pytest.mark.usefixtures("offline")

OK_BATCH = BatchOutcome(
    batch_id="c0", cluster_id=0, cluster="Web Development", n_skills=3,
    status="ok", calls=1, reason="", last_error="",
)
FAILED_BATCH = BatchOutcome(
    batch_id="noise", cluster_id=None, cluster="Other", n_skills=2,
    status="failed", calls=3, reason="replies rejected", last_error="missing ratings for 1 skills: Bash",
)
RATINGS = (
    Rating(skill="React", cluster_id=0, cluster="Web Development", difficulty="medium", batch_id="c0"),
    Rating(skill="CSS", cluster_id=0, cluster="Web Development", difficulty="easy", batch_id="c0"),
    Rating(skill="Kubernetes", cluster_id=0, cluster="Web Development", difficulty="hard", batch_id="c0"),
    Rating(skill="Bash", cluster_id=None, cluster="Other", difficulty=None, batch_id="noise"),
    Rating(skill="Agile", cluster_id=None, cluster="Other", difficulty=None, batch_id="noise"),
)


def make(ratings=RATINGS, batches=(OK_BATCH, FAILED_BATCH)) -> store.RatingsFile:
    return store.make_ratings_file(
        taxonomy_version="sha256:aaaaaaaaaaaa", alias_table_version="sha256:bbbbbbbbbbbb",
        prompt_version="difficulty_v1", prompt_sha256="0" * 64, model="fixture-model",
        backend="voyager", temperature=0.0, reasoning_effort="none",
        batches=list(batches), ratings=list(ratings),
    )


def ratings_path(tmp_path: Path) -> Path:
    return paths.difficulty_dir(tmp_path) / store.RATINGS_FILE


def test_round_trip_and_version(tmp_path: Path) -> None:
    assert paths.difficulty_dir(tmp_path) == tmp_path / "difficulty"
    data = make()
    path = ratings_path(tmp_path)
    store.write_ratings(path, data)
    assert store.read_ratings(path) == data

    raw = json.loads(path.read_text(encoding="utf-8"))
    assert set(raw) == {
        "format", "version", "taxonomy_version", "alias_table_version", "prompt_version",
        "prompt_sha256", "model", "backend", "temperature", "reasoning_effort", "scope_note",
        "n_skills", "counts", "batches", "ratings",
    }
    assert raw["format"] == "skill_difficulty_v1"
    assert raw["scope_note"] == store.SCOPE_NOTE
    assert raw["n_skills"] == 5
    assert raw["counts"] == {"easy": 1, "medium": 1, "hard": 1, "unrated": 2}
    assert [b["batch_id"] for b in raw["batches"]] == ["c0", "noise"]
    assert [r["skill"] for r in raw["ratings"]] == ["React", "CSS", "Kubernetes", "Bash", "Agile"]
    assert raw["version"].startswith("sha256:") and len(raw["version"]) == len("sha256:") + 12

    assert make().version == data.version
    changed = (dataclasses.replace(RATINGS[0], difficulty="hard"), *RATINGS[1:])
    assert make(ratings=changed).version != data.version


def test_read_rejects_tampered_or_malformed(tmp_path: Path) -> None:
    path = ratings_path(tmp_path)
    store.write_ratings(path, make())
    original = json.loads(path.read_text(encoding="utf-8"))

    def write_raw(obj: dict) -> None:
        path.write_text(json.dumps(obj), encoding="utf-8")

    tampered = json.loads(json.dumps(original))
    tampered["ratings"][0]["difficulty"] = "easy"
    write_raw(tampered)
    with pytest.raises(ValueError, match=r"version sha256:\w+ does not match sha256:\w+"):
        store.read_ratings(path)

    wrong_format = dict(original, format="x")
    write_raw(wrong_format)
    with pytest.raises(ValueError, match=r"ratings file .* is malformed: .*format"):
        store.read_ratings(path)

    missing = {k: v for k, v in original.items() if k != "ratings"}
    write_raw(missing)
    with pytest.raises(ValueError, match=r"ratings file .* is malformed: .*'ratings'"):
        store.read_ratings(path)

    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="is malformed"):
        store.read_ratings(path)

    path.unlink()
    with pytest.raises(FileNotFoundError):
        store.read_ratings(path)


def test_make_rejects_inconsistent_content() -> None:
    react, css, k8s, bash, agile = RATINGS
    cases = [
        ([dataclasses.replace(react, difficulty="trivial"), css, k8s, bash, agile], "trivial"),
        ([react, css, dataclasses.replace(k8s, skill="REACT"), bash, agile], "more than once"),
        ([react, css, k8s, bash, dataclasses.replace(agile, batch_id="c9")], "unknown batch"),
        ([react, css, k8s, bash, dataclasses.replace(agile, difficulty="easy")], "failed"),
        ([dataclasses.replace(react, difficulty=None), css, k8s, bash, agile], "is ok"),
    ]
    for ratings, message in cases:
        with pytest.raises(ValueError, match=message):
            make(ratings=ratings)

    with pytest.raises(ValueError, match="unique"):
        make(batches=(OK_BATCH, dataclasses.replace(FAILED_BATCH, batch_id="c0")))
    with pytest.raises(ValueError, match="n_skills"):
        make(batches=(dataclasses.replace(OK_BATCH, n_skills=4), FAILED_BATCH))
