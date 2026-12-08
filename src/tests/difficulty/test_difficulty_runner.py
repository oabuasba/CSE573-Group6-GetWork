import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from getwork import paths
from getwork.difficulty import batches, rate, runner, store
from getwork.llm.client import FatalLLMError, LLMRequest
from getwork.llm.fake import FakeLLMClient
from getwork.taxonomy.model import Cluster, Taxonomy, make_taxonomy

pytestmark = pytest.mark.usefixtures("offline")

NOW = datetime(2026, 12, 7, 15, 30, 0, tzinfo=timezone.utc)
LOG_NAME = "rate_20261207T153000Z.log"
CFG = rate.RateConfig(model="test-model", backend="voyager", reasoning_effort="none")
LEVELS = {
    "React": "medium", "CSS": "easy", "TypeScript": "medium",
    "Docker": "medium", "Kubernetes": "hard",
    "Git": "easy", "Jest": "easy",
}
PLAN_KEYS = {
    "artifacts_dir", "taxonomy_version", "n_skills", "n_clusters", "n_noise", "max_batch",
    "calls", "max_calls", "model", "prompt_version", "batches", "output", "output_exists",
}


def taxonomy() -> Taxonomy:
    clusters = [
        Cluster(id=0, name="Web Development", skills=("React", "CSS", "TypeScript")),
        Cluster(id=1, name="DevOps and CI/CD", skills=("Docker", "Kubernetes")),
        Cluster(id=2, name="Build and Test Automation", skills=("Git", "Jest")),
    ]
    return make_taxonomy(clusters, [], "sha256:bbbbbbbbbbbb", {})


def listed_skills(request: LLMRequest) -> list[str]:
    original = request.user.split("\n\nYour previous reply was rejected")[0]
    return [line[2:] for line in original.split("\n") if line.startswith("- ")]


def answer(skills: list[str]) -> str:
    return json.dumps({"ratings": [{"skill": s, "difficulty": LEVELS[s]} for s in skills]})


def run_tree(root: Path, client: FakeLLMClient, *, force: bool = False,
             secrets: tuple[str, ...] = ()) -> tuple[int, dict]:
    return runner.rate_tree(
        root=root, tax=taxonomy(), client=client, cfg=CFG, secrets=secrets,
        max_batch=batches.MAX_BATCH_SKILLS, force=force, now=NOW, sleep=lambda s: None,
    )


def log_files(root: Path) -> list[Path]:
    return sorted(paths.difficulty_dir(root).glob("rate_*.log"))


def test_make_plan_counts(tmp_path: Path) -> None:
    tax = taxonomy()
    plan = runner.make_plan(tax, root=tmp_path, max_batch=200, model="m")

    assert set(plan) == PLAN_KEYS
    assert plan["calls"] == 3
    assert plan["max_calls"] == 9
    assert plan["n_skills"] == 7
    assert plan["n_clusters"] == 3
    assert plan["n_noise"] == 0
    assert plan["taxonomy_version"] == tax.version
    assert plan["model"] == "m"
    assert plan["prompt_version"] == "difficulty_v1"
    assert plan["batches"][0] == {"batch_id": "c0", "cluster": "Web Development", "n_skills": 3}
    assert plan["output"] == str(tmp_path / "difficulty" / "skill_difficulty.json")
    assert plan["output_exists"] is False
    assert not (tmp_path / "difficulty").exists()

    split = runner.make_plan(tax, root=tmp_path, max_batch=2, model=None, max_attempts=3)
    assert split["calls"] == 4
    assert split["max_calls"] == 12


def test_open_log_never_overwrites(tmp_path: Path) -> None:
    directory = tmp_path / "difficulty"
    first_path, first = runner.open_log(directory, NOW)
    first.write("first run\n")
    first.close()

    second_path, second = runner.open_log(directory, NOW)
    second.write("second run\n")
    second.close()

    assert first_path.name == LOG_NAME
    assert second_path.name == "rate_20261207T153000Z_2.log"
    assert first_path.read_text(encoding="utf-8") == "first run\n"
    assert second_path.read_text(encoding="utf-8") == "second run\n"


def test_rate_tree_writes_file_and_log(tmp_path: Path) -> None:
    def handler(request: LLMRequest) -> str:
        logs = log_files(tmp_path)
        assert len(logs) == 1
        assert logs[0].read_text(encoding="utf-8").startswith("plan: ")
        return answer(listed_skills(request))

    code, summary = run_tree(tmp_path, FakeLLMClient(handler=handler))

    assert code == 0
    output = tmp_path / "difficulty" / "skill_difficulty.json"
    data = store.read_ratings(output)
    tax = taxonomy()
    assert data.taxonomy_version == tax.version
    assert data.alias_table_version == tax.alias_table_version
    assert data.prompt_version == "difficulty_v1"
    assert data.prompt_sha256 == batches.prompt_sha256()
    assert data.model == "test-model"
    assert data.backend == "voyager"
    assert data.temperature == 0
    assert data.reasoning_effort == "none"
    assert {r.skill: r.difficulty for r in data.ratings} == LEVELS

    assert set(summary) == {
        "ratings_file", "version", "n_skills", "n_rated", "n_failed_batches", "counts",
        "calls", "retries", "log_file",
    }
    assert summary["ratings_file"] == str(output)
    assert summary["version"] == data.version
    assert (summary["n_skills"], summary["n_rated"], summary["n_failed_batches"]) == (7, 7, 0)
    assert summary["counts"] == {"easy": 3, "medium": 3, "hard": 1, "unrated": 0}
    assert (summary["calls"], summary["retries"]) == (3, 0)

    log_path = tmp_path / "difficulty" / LOG_NAME
    assert summary["log_file"] == str(log_path)
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("plan: ")
    assert json.loads(lines[0][len("plan: "):])["calls"] == 3
    assert lines[1] == "model: test-model backend: voyager prompt: difficulty_v1 temperature: 0"
    assert lines[2].startswith("rated 1/3: batch c0")
    assert lines[-1] == (
        f"wrote {output} version {data.version}: 7/7 rated, 0 failed batches"
    )


def test_rate_tree_refuses_existing_output(tmp_path: Path) -> None:
    output = tmp_path / "difficulty" / "skill_difficulty.json"
    output.parent.mkdir(parents=True)
    output.write_text("{}", encoding="utf-8")
    client = FakeLLMClient(script=[])

    with pytest.raises(ValueError, match="already exists; delete it or pass --force"):
        run_tree(tmp_path, client)

    assert log_files(tmp_path) == []
    assert client.calls == []
    assert output.read_text(encoding="utf-8") == "{}"


def test_rate_tree_failure_modes(tmp_path: Path) -> None:
    def reject_web(request: LLMRequest) -> str:
        skills = listed_skills(request)
        return answer(skills[:-1]) if "React" in skills else answer(skills)

    failed_root = tmp_path / "failed"
    code, summary = run_tree(failed_root, FakeLLMClient(handler=reject_web))
    assert code == 1
    assert summary["n_failed_batches"] == 1
    assert summary["n_rated"] == 4
    data = store.read_ratings(failed_root / "difficulty" / "skill_difficulty.json")
    assert [b.status for b in data.batches] == ["failed", "ok", "ok"]

    fatal_root = tmp_path / "fatal"
    secret = "sk-test-secret"
    script = ["not json", FatalLLMError(f"unauthorized for key {secret}", status=401)]
    with pytest.raises(FatalLLMError):
        run_tree(fatal_root, FakeLLMClient(script=script), secrets=(secret,))
    assert not (fatal_root / "difficulty" / "skill_difficulty.json").exists()
    log_text = (fatal_root / "difficulty" / LOG_NAME).read_text(encoding="utf-8")
    last_two = log_text.splitlines()[-2:]
    assert last_two[0].startswith("rejected batch c0 attempt 1: ")
    assert last_two[1] == "fatal: unauthorized for key ***"
    assert secret not in log_text
