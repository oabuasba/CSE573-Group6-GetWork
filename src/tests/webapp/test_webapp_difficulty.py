import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from artifact_helpers import build_artifacts
from fastapi import FastAPI
from fastapi.testclient import TestClient

from getwork import paths
from getwork.difficulty import store
from getwork.difficulty.index import DifficultyIndex
from getwork.difficulty.store import BatchOutcome, Rating
from getwork.webapp import api, cli, demo, explain, models

pytestmark = pytest.mark.usefixtures("offline")

FIXTURES = Path(__file__).resolve().parents[2] / "web" / "src" / "fixtures"
LEVEL_CYCLE = ("easy", "medium", "hard")
NOTE_PREFIX = "note: skill difficulty ratings not loaded ("
LOADED_PREFIX = "Difficulty ratings: "


class RecordingRun:
    def __init__(self) -> None:
        self.calls: list[tuple[FastAPI, dict]] = []

    def __call__(self, app: FastAPI, **kwargs: object) -> None:
        self.calls.append((app, kwargs))


def make_ratings(skills: Sequence[str], taxonomy_version: str) -> store.RatingsFile:
    """One ok batch rating every given skill, cycling through the three levels."""
    ratings = [
        Rating(skill=skill, cluster_id=0, cluster="Any", difficulty=LEVEL_CYCLE[i % 3], batch_id="c0")
        for i, skill in enumerate(skills)
    ]
    batch = BatchOutcome(
        batch_id="c0", cluster_id=0, cluster="Any", n_skills=len(ratings),
        status="ok", calls=1, reason="", last_error="",
    )
    return store.make_ratings_file(
        taxonomy_version=taxonomy_version, alias_table_version="sha256:bbbbbbbbbbbb",
        prompt_version="difficulty_v1", prompt_sha256="0" * 64, model="fixture-model",
        backend="voyager", temperature=0.0, reasoning_effort="none",
        batches=[batch], ratings=ratings,
    )


def demo_client(difficulty: DifficultyIndex | None = None) -> TestClient:
    app = api.create_app(demo.DemoEngine(), explain.TemplateExplainer(), difficulty=difficulty)
    return TestClient(app)


def corpus_match(client: TestClient, *, direction: str, doc_id: str) -> dict:
    body = {"direction": direction, "query": {"kind": "corpus", "id": doc_id}}
    reply = client.post("/api/match", json=body)
    assert reply.status_code == 200, reply.text
    return reply.json()


def demo_posting() -> dict:
    return demo_client().get("/api/examples", params={"side": "posting"}).json()["items"][0]


def demo_resume_id() -> str:
    return demo_client().get("/api/examples", params={"side": "resume"}).json()["items"][0]["id"]


def test_match_carries_difficulty_for_candidates() -> None:
    posting = demo_posting()
    skills = [s["skill"] for s in posting["skills"]]
    assert len(skills) >= 2
    rated, unrated = skills[:-1], skills[-1]
    data = make_ratings([s.lower() for s in rated], taxonomy_version="sha256:demo")
    client = demo_client(DifficultyIndex(data))

    body = corpus_match(client, direction="posting_to_resume", doc_id=posting["id"])
    assert models.MatchResponse.model_validate(body).skill_difficulty is not None
    difficulty = body["skill_difficulty"]
    assert difficulty["version"] == data.version
    assert difficulty["prompt_version"] == "difficulty_v1"
    assert difficulty["model"] == "fixture-model"
    query_skills = [s["skill"] for s in body["query"]["skills"]]
    assert set(difficulty["ratings"]) == set(rated)
    assert set(difficulty["ratings"]) <= set(query_skills)
    assert unrated not in difficulty["ratings"]
    assert set(difficulty["ratings"].values()) <= set(LEVEL_CYCLE)

    contract = json.loads((FIXTURES / "contract.json").read_text(encoding="utf-8"))
    assert models.MatchResponse.model_validate(contract["match"]).skill_difficulty is None


def test_no_difficulty_for_jobs_or_without_index() -> None:
    posting = demo_posting()
    data = make_ratings([s["skill"] for s in posting["skills"]], taxonomy_version="sha256:demo")
    with_index = demo_client(DifficultyIndex(data))
    jobs = corpus_match(with_index, direction="resume_to_posting", doc_id=demo_resume_id())
    assert "skill_difficulty" in jobs and jobs["skill_difficulty"] is None

    without_index = demo_client()
    for direction, doc_id in (("posting_to_resume", posting["id"]),
                              ("resume_to_posting", demo_resume_id())):
        body = corpus_match(without_index, direction=direction, doc_id=doc_id)
        assert "skill_difficulty" in body and body["skill_difficulty"] is None


def write_tree_ratings(root: Path, *, taxonomy_version: str) -> store.RatingsFile:
    data = make_ratings(["Python", "SQL", "Docker"], taxonomy_version=taxonomy_version)
    store.write_ratings(paths.difficulty_dir(root) / store.RATINGS_FILE, data)
    return data


def serve_tree(root: Path) -> tuple[int, TestClient | None]:
    run = RecordingRun()
    code = cli.main(["serve", "--artifacts-dir", str(root)], environ={}, run=run)
    return code, TestClient(run.calls[0][0]) if run.calls else None


def candidate_match(client: TestClient) -> dict:
    return corpus_match(client, direction="posting_to_resume", doc_id="p-1")


def stderr_lines(err: str, prefix: str) -> list[str]:
    return [line for line in err.splitlines() if line.startswith(prefix)]


def test_serve_loads_ratings_from_tree(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "art"
    _, tax = build_artifacts(root)
    data = write_tree_ratings(root, taxonomy_version=tax.version)

    code, client = serve_tree(root)
    assert code == 0 and client is not None
    err = capsys.readouterr().err
    assert stderr_lines(err, LOADED_PREFIX) == [f"Difficulty ratings: {data.version} (3 rated skills)"]
    assert stderr_lines(err, NOTE_PREFIX) == []

    body = candidate_match(client)
    query_skills = [s["skill"] for s in body["query"]["skills"]]
    assert body["skill_difficulty"]["version"] == data.version
    assert set(body["skill_difficulty"]["ratings"]) == {"Python", "SQL"} & set(query_skills)
    assert body["skill_difficulty"]["ratings"]

    assert cli.main(["check", "--artifacts-dir", str(root)], environ={}) == 0
    captured = capsys.readouterr()
    models.HealthResponse.model_validate_json(captured.out)
    assert stderr_lines(captured.err, LOADED_PREFIX)


def test_serve_notes_missing_or_stale_ratings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "art"
    build_artifacts(root)
    for write_stale in (False, True):
        if write_stale:
            write_tree_ratings(root, taxonomy_version="sha256:000000000000")
        code, client = serve_tree(root)
        assert code == 0 and client is not None
        err = capsys.readouterr().err
        notes = stderr_lines(err, NOTE_PREFIX)
        assert len(notes) == 1
        assert notes[0].endswith("; the candidates plot shows every skill as Unrated")
        assert stderr_lines(err, LOADED_PREFIX) == []
        assert candidate_match(client)["skill_difficulty"] is None

    assert cli.main(["serve", "--demo"], run=RecordingRun()) == 0
    err = capsys.readouterr().err
    assert stderr_lines(err, NOTE_PREFIX) == [] and stderr_lines(err, LOADED_PREFIX) == []


def test_candidates_plot_fixture_matches_backend() -> None:
    raw = json.loads((FIXTURES / "candidates_plot.json").read_text(encoding="utf-8"))
    response = models.MatchResponse.model_validate(raw["match"])
    assert response.direction == "posting_to_resume"
    assert len(response.matches) >= 4
    for match in response.matches:
        expected = explain.build_evidence("posting_to_resume", response.query, match.document)
        assert match.evidence.model_dump() == expected.model_dump()

    assert response.skill_difficulty is not None
    ratings = response.skill_difficulty.ratings
    assert set(ratings.values()) == set(LEVEL_CYCLE)
    query_skills = [s.skill for s in response.query.skills]
    assert set(ratings) <= set(query_skills)
    assert any(skill not in ratings for skill in query_skills)
    assert any(m.evidence.shared for m in response.matches)
    assert any(m.evidence.related for m in response.matches)
    assert any(m.evidence.gaps for m in response.matches)
