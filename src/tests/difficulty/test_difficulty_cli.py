import json
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from getwork.difficulty import cli
from getwork.llm.client import FatalLLMError, LLMRequest
from getwork.llm.fake import FakeLLMClient
from getwork.taxonomy.model import Cluster, make_taxonomy, save_taxonomy

pytestmark = pytest.mark.usefixtures("offline")

REPO = Path(__file__).resolve().parents[3]
GATE = {"USER_RUN_VOYAGER": "1"}
LEVELS = {"React": "medium", "CSS": "easy", "Docker": "medium", "Kubernetes": "hard",
          "Git": "easy", "Jest": "easy"}
NOW = datetime(2026, 12, 7, 15, 30, 0, tzinfo=timezone.utc)


def build_tree(tmp_path: Path) -> Path:
    root = tmp_path / "tree"
    clusters = [
        Cluster(id=0, name="Web Development", skills=("React", "CSS")),
        Cluster(id=1, name="DevOps and CI/CD", skills=("Docker", "Kubernetes")),
        Cluster(id=2, name="Build and Test Automation", skills=("Git", "Jest")),
    ]
    tax = make_taxonomy(clusters, [], "sha256:bbbbbbbbbbbb", {})
    save_taxonomy(root / "taxonomy" / "taxonomy.json", tax)
    return root


def listed_skills(request: LLMRequest) -> list[str]:
    original = request.user.split("\n\nYour previous reply was rejected")[0]
    return [line[2:] for line in original.split("\n") if line.startswith("- ")]


def answer(request: LLMRequest) -> str:
    skills = listed_skills(request)
    return json.dumps({"ratings": [{"skill": s, "difficulty": LEVELS[s]} for s in skills]})


def forbidden(request: LLMRequest) -> str:
    raise AssertionError("no model call is allowed here")


def run(argv: list[str], *, client: FakeLLMClient | None = None,
        environ: dict | None = None) -> int:
    return cli.main(
        argv, llm_client=client, environ=GATE if environ is None else environ,
        sleep=lambda s: None, now=lambda: NOW,
    )


def tree_files(root: Path) -> set[Path]:
    return set(root.rglob("*"))


def test_plan_is_offline(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = build_tree(tmp_path)
    before = tree_files(root)

    code = run(["plan", "--artifacts-dir", str(root), "--model", "m"],
               client=FakeLLMClient(handler=forbidden), environ={})

    assert code == 0
    out, err = capsys.readouterr()
    plan = json.loads(out)
    assert plan["calls"] == 3
    assert plan["max_calls"] == 9
    assert plan["model"] == "m"
    assert plan["output_exists"] is False
    assert err.strip() == (
        "plan: 3 model calls (one per batch), at most 9 with validation retries, "
        "6 skills; no call was made"
    )
    assert tree_files(root) == before


def test_rate_requires_user_run_gate(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = build_tree(tmp_path)
    client = FakeLLMClient(handler=forbidden)

    for environ in ({}, {"USER_RUN_VOYAGER": "0"}):
        code = run(["rate", "--artifacts-dir", str(root), "--model", "m"],
                   client=client, environ=environ)
        assert code == 2
        assert capsys.readouterr().err.strip() == f"error: {cli.GATE_MESSAGE}"

    assert client.calls == []
    assert not (root / "difficulty").exists()


def test_rate_end_to_end_with_fake(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = build_tree(tmp_path)
    argv = ["rate", "--artifacts-dir", str(root), "--model", "m"]

    assert run(argv, client=FakeLLMClient(handler=answer)) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["ratings_file"] == str(root / "difficulty" / "skill_difficulty.json")
    assert (summary["n_skills"], summary["n_rated"], summary["calls"]) == (6, 6, 3)

    second = FakeLLMClient(handler=answer)
    assert run(argv, client=second) == 2
    assert "already exists" in capsys.readouterr().err
    assert second.calls == []

    assert run([*argv, "--force"], client=FakeLLMClient(handler=answer)) == 0
    logs = sorted(p.name for p in (root / "difficulty").glob("rate_*.log"))
    assert logs == ["rate_20261207T153000Z.log", "rate_20261207T153000Z_2.log"]


def test_rate_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def reject_web(request: LLMRequest) -> str:
        skills = listed_skills(request)
        if "React" in skills:
            return json.dumps({"ratings": [{"skill": "React", "difficulty": "medium"}]})
        return answer(request)

    root = build_tree(tmp_path)
    argv = ["rate", "--artifacts-dir", str(root), "--model", "m", "--force"]
    assert run(argv, client=FakeLLMClient(handler=reject_web)) == 1
    assert json.loads(capsys.readouterr().out)["n_failed_batches"] == 1

    secret = "sk-cli-secret"
    fatal = FakeLLMClient(script=[FatalLLMError(f"bad key {secret}", status=401)])
    assert run(argv, client=fatal, environ={**GATE, "VOYAGER_API_KEY": secret}) == 3
    err = capsys.readouterr().err
    assert "error: bad key ***" in err
    assert secret not in err

    missing = tmp_path / "empty"
    assert run(["rate", "--artifacts-dir", str(missing), "--model", "m"],
               client=FakeLLMClient(handler=forbidden)) == 2
    expected = missing / "taxonomy" / "taxonomy.json"
    assert f"taxonomy file not found: {expected}" in capsys.readouterr().err

    assert run(["rate", "--artifacts-dir", str(root)], client=FakeLLMClient(handler=forbidden),
               environ=GATE) == 2
    assert "--model is required" in capsys.readouterr().err


def test_script_export_and_readme(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["scripts"]["skill-difficulty"] == "getwork.difficulty.cli:main"
    package_data = pyproject["tool"]["setuptools"]["package-data"]
    assert "prompts/*.md" in package_data["getwork.difficulty"]

    root = build_tree(tmp_path)
    assert run(["rate", "--artifacts-dir", str(root), "--model", "m"],
               client=FakeLLMClient(handler=answer)) == 0
    capsys.readouterr()

    assert run(["export", "--artifacts-dir", str(root)], environ={}) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["n_ratings"] == 6
    assert result["n_sample"] == 6
    assert Path(result["spotcheck_csv"]).exists()

    assert run(["export", "--artifacts-dir", str(root)], environ={}) == 2
    assert "may hold your answers" in capsys.readouterr().err

    readme = (REPO / "src" / "getwork" / "difficulty" / "README.md").read_text(encoding="utf-8")
    for phrase in ("skill-difficulty plan", "USER_RUN_VOYAGER=1", "skill-difficulty export",
                   "spotcheck.csv", "80%"):
        assert phrase in readme
